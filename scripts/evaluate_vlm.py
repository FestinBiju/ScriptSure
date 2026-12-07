"""Paired local evaluation. All document artifacts stay in an ignored run directory."""

import argparse
import base64
import ctypes
import hashlib
import json
import os
import platform
import subprocess
import sys
import threading
import time
from dataclasses import asdict, replace
from io import BytesIO
from pathlib import Path

import numpy as np
from PIL import Image
from pydantic import BaseModel

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))

from app.config import Settings  # noqa: E402
from app.evaluation import EvaluationCorpus, measure_page, raster  # noqa: E402
from app.pipeline import decode_image, load_pipeline  # noqa: E402
from app.vlm.contracts import POLICY_ID  # noqa: E402


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def json_default(value):
    if isinstance(value, BaseModel):
        return value.model_dump()
    if isinstance(value, Path):
        return str(value)
    raise TypeError(type(value).__name__)


def write_json(path, value):
    path.write_text(json.dumps(value, indent=2, default=json_default), encoding="utf-8")


def backend_peak_rss():
    if os.name != "nt":
        import resource

        return resource.getrusage(resource.RUSAGE_SELF).ru_maxrss * (
            1 if sys.platform == "darwin" else 1024
        )

    class Counters(ctypes.Structure):
        _fields_ = [("cb", ctypes.c_ulong), ("faults", ctypes.c_ulong)] + [
            (name, ctypes.c_size_t)
            for name in (
                "peak",
                "working",
                "poolpeak",
                "pool",
                "nonpeak",
                "non",
                "page",
                "pagepeak",
            )
        ]

    counters = Counters()
    counters.cb = ctypes.sizeof(counters)
    kernel = ctypes.windll.kernel32
    kernel.GetCurrentProcess.restype = ctypes.c_void_p
    ctypes.windll.psapi.GetProcessMemoryInfo.argtypes = [
        ctypes.c_void_p,
        ctypes.c_void_p,
        ctypes.c_ulong,
    ]
    if ctypes.windll.psapi.GetProcessMemoryInfo(
        kernel.GetCurrentProcess(), ctypes.byref(counters), counters.cb
    ):
        return counters.peak
    return None


class GPUSampler:
    """Device-wide samples include other apps; not a per-model allocation claim."""

    def __init__(self):
        self.peak = None
        self.name = None
        self.stop = threading.Event()
        self.thread = threading.Thread(target=self.run, daemon=True)

    def run(self):
        while not self.stop.is_set():
            try:
                text = subprocess.check_output(
                    ["nvidia-smi", "--query-gpu=name,memory.used", "--format=csv,noheader,nounits"],
                    text=True,
                    stderr=subprocess.DEVNULL,
                    timeout=3,
                    creationflags=subprocess.CREATE_NO_WINDOW if os.name == "nt" else 0,
                )
                row = text.splitlines()[0].rsplit(",", 1)
                self.name = row[0].strip()
                self.peak = max(self.peak or 0, int(row[1]))
            except (OSError, subprocess.SubprocessError, ValueError, IndexError):
                pass
            self.stop.wait(1)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("corpus", type=Path)
    parser.add_argument("--mode", choices=["legacy", "vlm-direct", "vlm-grounded"], required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--page", action="append", help="Repeat for a declared subset")
    parser.add_argument("--max-views", type=int)
    parser.add_argument("--no-audit", action="store_true")
    parser.add_argument("--no-context", action="store_true")
    args = parser.parse_args()
    target = args.output.resolve()
    if not target.is_relative_to((ROOT / ".runtime/vlm-phi").resolve()):
        parser.error("Keep private outputs inside this worktree's .runtime/vlm-phi/")
    if target.exists():
        parser.error("Run directory exists; preserve previous results")
    corpus = EvaluationCorpus.model_validate_json(args.corpus.read_text(encoding="utf-8"))
    pages = [p for p in corpus.pages if not args.page or p.id in args.page]
    if not pages or (args.page and set(args.page) - {p.id for p in pages}):
        parser.error("Unknown or empty page selection")
    settings = replace(Settings(), pipeline_mode=args.mode)
    if args.max_views:
        settings = replace(settings, vlm_max_views=args.max_views)
    if args.no_audit:
        settings = replace(settings, vlm_audit=False)
    if args.no_context:
        settings = replace(settings, vlm_context_reading=False)
    target.mkdir(parents=True)
    manifest = {
        "mode": args.mode,
        "policy": corpus.policy,
        "policy_id": POLICY_ID,
        "corpus_sha256": sha(args.corpus),
        "page_ids": [p.id for p in pages],
        "code_head": subprocess.check_output(
            ["git", "rev-parse", "HEAD"], cwd=ROOT, text=True
        ).strip(),
        "source_sha256": {
            str(p.relative_to(ROOT)): sha(p)
            for directory in (ROOT / "backend/app", ROOT / "scripts")
            for p in directory.rglob("*.py")
        },
        "settings": asdict(settings),
        "platform": platform.platform(),
        "development_exposed": any(p.previously_used_for_development for p in pages),
        "independently_reviewed": all(p.independently_reviewed for p in pages),
        "ocr_transcription_truth_available": any(p.lines for p in pages),
        "opacity": "RGB exactly zero AND committed mask bitmap",
        "ink_threshold": 170,
        "runtime_lock": json.loads(settings.vlm_lock.read_text())
        if args.mode != "legacy"
        else None,
        "ocr_weights": {p.name: sha(p) for p in settings.model_dir.glob("*.onnx")}
        if args.mode != "vlm-direct"
        else {},
    }
    write_json(target / "manifest.json", manifest)
    sampler = GPUSampler()
    sampler.thread.start()
    rows = []
    try:
        start = time.monotonic()
        pipeline, setup_error = None, None
        try:
            pipeline = load_pipeline(settings)
        except Exception as exc:
            setup_error = type(exc).__name__
        load_seconds = time.monotonic() - start
        for index, page in enumerate(pages):
            start = time.monotonic()
            trace, error, result = {}, None, None
            try:
                data = (args.corpus.parent / page.image).resolve().read_bytes()
                source = decode_image(data, settings)
                if source.size != (page.width, page.height):
                    raise ValueError("Input dimensions differ from annotations")
            except Exception as exc:
                rows.append(
                    dict(
                        id=page.id,
                        error=type(exc).__name__,
                        error_stage="input",
                        completed=False,
                        elapsed_seconds=time.monotonic() - start,
                        review_regions=None,
                    )
                )
                write_json(target / "pages.json", rows)
                print(f"Page {index + 1}/{len(pages)}: input error", flush=True)
                continue
            try:
                if pipeline is None:
                    raise RuntimeError("Model setup failed")
                result = pipeline.process(data, "document.png", trace=trace)
                output = Image.open(BytesIO(base64.b64decode(result.masked_image_base64))).convert(
                    "RGB"
                )
                mask = trace.pop("mask_bitmap", None)
                if mask is None:
                    mask = Image.fromarray(
                        raster(source.size, trace["mask_polygons"]).astype("uint8") * 255
                    )
                mask.save(target / f"page-{index:03d}-mask.png")
                output.save(target / f"page-{index:03d}-output.png")
                write_json(target / f"page-{index:03d}-result.json", result)
                write_json(target / f"page-{index:03d}-trace.json", trace)
            except Exception as exc:
                error = type(exc).__name__  # Never print exception bodies with patient data.
                output, mask = source.copy(), Image.new("L", source.size)
            elapsed = time.monotonic() - start
            row = measure_page(
                page, source, output, corpus.policy, completed=error is None, mask_bitmap=mask
            )
            row.update(
                id=page.id,
                input_sha256=hashlib.sha256(data).hexdigest(),
                error=error,
                elapsed_seconds=elapsed,
                split=page.split,
                review_regions=len(result.review_regions) if result else None,
                coverage=result.coverage.model_dump() if result and result.coverage else None,
            )
            rows.append(row)
            write_json(target / "pages.json", rows)
            print(
                f"Page {index + 1}/{len(pages)}: "
                f"{'error' if error else 'evaluated'}; {elapsed:.1f}s",
                flush=True,
            )
        keys = [
            "evaluated_fields",
            "incomplete_fields",
            "sensitive_ink_pixels",
            "leaked_ink_pixels",
            "preservation_ink_pixels",
            "changed_preservation_ink_pixels",
            "overlap_ink_pixels",
        ]
        report = {
            "mode": args.mode,
            "input_pages": len(pages),
            "failed_pages": sum(bool(r["error"]) for r in rows),
            "setup_error": setup_error,
            "unscorable_input_pages": sum(r.get("error_stage") == "input" for r in rows),
            "preservation_scored_pages": sum(
                r.get("changed_preservation_ink_pixels") is not None for r in rows
            ),
            "totals": {key: sum(r.get(key) or 0 for r in rows) for key in keys},
            "load_seconds": load_seconds,
            "latency_seconds_p50_p95": np.percentile(
                [r["elapsed_seconds"] for r in rows], [50, 95]
            ).tolist(),
            "review_regions": sum(r["review_regions"] or 0 for r in rows),
            "backend_peak_rss_bytes": backend_peak_rss(),
            "device_wide_sampled_peak_vram_mib": sampler.peak,
            "gpu": sampler.name,
            "memory_limitations": (
                "Backend RSS excludes Ollama; GPU samples include other applications."
            ),
            "validation": "Development research; held-out improvement not established.",
        }
        write_json(target / "summary.json", report)
        print(json.dumps(report, indent=2))
    finally:
        sampler.stop.set()
        sampler.thread.join(timeout=4)


if __name__ == "__main__":
    main()
