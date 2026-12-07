"""Evaluate local full-page annotations, or isolate a stage with reference inputs.

All outputs can contain PHI: use an ignored .runtime directory. No images are uploaded.
Reference-input modes are diagnostics, never end-to-end accuracy measurements.
"""

import argparse
import base64
import hashlib
import json
import platform
import subprocess
import sys
import time
from dataclasses import asdict, replace
from importlib.metadata import PackageNotFoundError, version
from io import BytesIO
from pathlib import Path
from types import SimpleNamespace

import numpy as np
from PIL import Image

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))

from app.config import Settings  # noqa: E402
from app.evaluation import EvaluationCorpus, measure_page, policy_action, reading_metrics  # noqa: E402
from app.pipeline import Pipeline, decode_image, load_pipeline, redact  # noqa: E402
from app.schemas import Line, Region  # noqa: E402


def file_fingerprints(paths):
    fingerprints = {}
    for path in sorted(paths):
        if path.is_file():
            with path.open("rb") as stream:
                fingerprints[path.name] = hashlib.file_digest(stream, "sha256").hexdigest()
    return fingerprints


def peak_memory_bytes():
    if sys.platform == "win32":
        import ctypes
        from ctypes import wintypes

        class Counters(ctypes.Structure):
            _fields_ = [("cb", wintypes.DWORD), ("faults", wintypes.DWORD)] + [
                (name, ctypes.c_size_t)
                for name in (
                    "peak_working",
                    "working",
                    "peak_paged",
                    "paged",
                    "peak_nonpaged",
                    "nonpaged",
                    "pagefile",
                    "peak_pagefile",
                )
            ]

        counters = Counters()
        counters.cb = ctypes.sizeof(counters)
        function = ctypes.windll.psapi.GetProcessMemoryInfo
        function.argtypes = [wintypes.HANDLE, ctypes.POINTER(Counters), wintypes.DWORD]
        function.restype = wintypes.BOOL
        return (
            int(counters.peak_working)
            if function(-1, ctypes.byref(counters), counters.cb)
            else None
        )
    try:
        import resource

        peak = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
        return int(peak if sys.platform == "darwin" else peak * 1024)
    except ImportError:
        return None


def evaluate_one(page, data, pipeline, settings, diagnostic, telemetry=None):
    source = decode_image(data, settings)
    readings = []
    if diagnostic == "gold-phi":
        # Exercise the application's mask renderer with supplied region geometry.
        regions = []
        for annotation in page.annotations:
            if policy_action(annotation, "application-preserve-dates") != "mask":
                continue
            xs, ys = zip(*annotation.polygon, strict=True)
            kind = "GEOGRAPHIC" if annotation.kind == "ADDRESS" else annotation.kind
            regions.append(
                Region(
                    kind=kind,
                    box=[int(min(xs)), int(min(ys)), int(max(xs)), int(max(ys))],
                    scope="field",
                )
            )
        encoded, _, _ = redact(source, [], [], regions)
        return source, Image.open(BytesIO(base64.b64decode(encoded))).convert("RGB"), readings
    if diagnostic in {"gold-lines", "gold-text"}:
        if page.lines is None:
            raise ValueError("Reference lines are unavailable")
        if diagnostic == "gold-text":
            if any(row.text is None for row in page.lines):
                raise ValueError("Reference transcriptions are incomplete")
            readings = [Line(row.text, 1.0, row.polygon) for row in page.lines]
        else:
            readings = pipeline.ocr.recognize_regions(source, [row.polygon for row in page.lines])
        fixed = SimpleNamespace(name="Reference line input", extract=lambda image: readings)
        selected = Pipeline(
            fixed,
            pipeline.detector,
            replace(settings, pipeline_mode="legacy"),
            handwriting=pipeline.handwriting if diagnostic == "gold-lines" else None,
        )
    else:
        selected = pipeline
    trace = {}
    result = selected.process(data, page.id + ".png", trace=trace)
    if telemetry is not None:
        telemetry.update(
            {
                "application_status": result.status,
                "coverage": result.coverage.model_dump() if result.coverage else None,
                "review_regions": len(result.review_regions),
                "recovery_error_type": trace.get("recovery_error_type"),
            }
        )
    if not result.masked_image_base64:
        raise ValueError("No rendered output")
    output = Image.open(BytesIO(base64.b64decode(result.masked_image_base64))).convert("RGB")
    # Text returned by the application may be revised; only score line geometry/text
    # actually exposed by the instrumented path, never assign it to guessed boxes.
    return source, output, trace["lines"]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("corpus", type=Path)
    parser.add_argument("--output", type=Path)
    parser.add_argument("--validate-only", action="store_true")
    parser.add_argument("--trocr-model")
    parser.add_argument("--pipeline", choices=["legacy", "beta"], default="legacy")
    parser.add_argument(
        "--diagnostic",
        choices=["end-to-end", "gold-lines", "gold-text", "gold-phi"],
        default="end-to-end",
    )
    args = parser.parse_args()
    corpus = EvaluationCorpus.model_validate_json(args.corpus.read_text(encoding="utf-8"))
    if corpus.policy != "application-preserve-dates":
        parser.error("Select an explicit application-preserve-dates view for this application")
    if args.pipeline == "beta" and args.diagnostic != "end-to-end":
        parser.error("Reference-input diagnostics currently target the legacy downstream path")
    if args.validate_only:
        print(f"Valid corpus: {len(corpus.pages)} pages; policy={corpus.policy}")
        return
    if args.output is None or args.output.exists():
        parser.error("Provide a new --output directory; existing evaluation runs are immutable")
    args.output.mkdir(parents=True)
    options = {"pipeline_mode": args.pipeline}
    if args.trocr_model:
        options["trocr_model"] = args.trocr_model
    settings = Settings(**options)
    fingerprints = {
        "ppocr": file_fingerprints(settings.model_dir.glob(f"*_{settings.model_size}.onnx")),
        "orientation": file_fingerprints(settings.model_dir.glob("*cls*.onnx")),
        "trocr": file_fingerprints(Path(settings.trocr_model).glob("*"))
        if Path(settings.trocr_model).is_dir()
        else None,
    }
    source_fingerprints = file_fingerprints((ROOT / "backend" / "app").glob("*.py"))
    source_fingerprints.update(file_fingerprints([Path(__file__)]))
    start = time.perf_counter()
    if args.diagnostic == "gold-phi":
        pipeline = None
    elif args.diagnostic == "gold-text":
        from app.phi import PhiDetector

        pipeline = Pipeline(SimpleNamespace(name="Reference text"), PhiDetector(), settings)
    else:
        pipeline = load_pipeline(settings)
    initialization_ms = round((time.perf_counter() - start) * 1000)
    results = []
    for page in corpus.pages:
        started = time.perf_counter()
        row = {
            "id": page.id,
            "split": page.split,
            "provenance": page.provenance,
            "independently_reviewed": page.independently_reviewed,
        }
        source = None
        try:
            image_path = args.corpus.parent / page.image
            data = image_path.read_bytes()
            row["source_sha256"] = hashlib.sha256(data).hexdigest()
            source = decode_image(data, settings)
            telemetry = {}
            _, output, readings = evaluate_one(
                page, data, pipeline, settings, args.diagnostic, telemetry
            )
            row.update(telemetry)
            row.update(measure_page(page, source, output, corpus.policy))
            row["reading_metrics"] = (
                reading_metrics(page.lines, readings)
                if args.diagnostic != "gold-phi"
                else {"available": False}
            )
            output.save(args.output / (page.id + ".png"))
        except Exception as exc:
            row.update({"completed": False, "error_type": type(exc).__name__})
            if source is not None and source.size == (page.width, page.height):
                row.update(measure_page(page, source, source, corpus.policy, completed=False))
        row["elapsed_ms"] = round((time.perf_counter() - started) * 1000)
        results.append(row)
        print(f"{page.id}: {'processed' if row['completed'] else 'failed'}", flush=True)
    durations = [row["elapsed_ms"] for row in results]
    packages = {}
    for name in ("rapidocr", "torch", "transformers", "sentencepiece"):
        try:
            packages[name] = version(name)
        except PackageNotFoundError:
            packages[name] = None
    report = {
        "diagnostic": args.diagnostic,
        "pipeline": args.pipeline,
        "policy": corpus.policy,
        "corpus_sha256": hashlib.sha256(args.corpus.read_bytes()).hexdigest(),
        "code_revision": subprocess.check_output(
            ["git", "rev-parse", "HEAD"], cwd=ROOT, text=True
        ).strip(),
        "working_tree_dirty": bool(
            subprocess.check_output(["git", "status", "--porcelain"], cwd=ROOT, text=True)
        ),
        "settings": asdict(settings),
        "platform": platform.platform(),
        "dependencies": packages,
        "model_fingerprints": fingerprints,
        "source_fingerprints": source_fingerprints,
        "peak_process_memory_bytes": peak_memory_bytes(),
        "initialization_ms": initialization_ms,
        "pages": len(results),
        "failed_pages": sum(not row["completed"] for row in results),
        "p50_ms": float(np.percentile(durations, 50)) if durations else None,
        "p95_ms": float(np.percentile(durations, 95)) if durations else None,
        "results": results,
    }
    (args.output / "report.json").write_text(
        json.dumps(report, indent=2, default=str), encoding="utf-8"
    )
    if report["failed_pages"]:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
