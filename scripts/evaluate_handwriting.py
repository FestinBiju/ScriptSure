"""Real OCR + independent pixel checks on public and controlled medical images.

Run from the repo root with backend/.venv/Scripts/python.exe on Windows.
Public source images and raw responses stay in ignored .runtime/evaluation.
This small regression set is not a clinical validation or accuracy benchmark.
"""

import argparse
import base64
import hashlib
import json
import sys
from dataclasses import replace
from io import BytesIO
from pathlib import Path

import httpx
import numpy as np
from PIL import Image, ImageDraw

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))
sys.path.insert(0, str(ROOT / "scripts"))

from generate_example import font  # noqa: E402

from app.config import Settings  # noqa: E402
from app.pipeline import decode_image, load_pipeline  # noqa: E402


def fetch(case, destination):
    if destination.exists():
        data = destination.read_bytes()
    else:
        with httpx.Client(follow_redirects=True, timeout=60) as client:
            if "url" in case:
                url = case["url"]
            else:
                response = client.get(
                    "https://datasets-server.huggingface.co/rows",
                    params={
                        "dataset": case["dataset"],
                        "config": "default",
                        "split": case["split"],
                        "offset": case["row"],
                        "length": 1,
                    },
                )
                response.raise_for_status()
                url = response.json()["rows"][0]["row"]["image"]["src"]
                if case["revision"] not in url:
                    raise ValueError(
                        "Dataset revision changed; review annotations before updating."
                    )
            response = client.get(url)
            response.raise_for_status()
            data = response.content
        destination.write_bytes(data)
    if hashlib.sha256(data).hexdigest() != case["sha256"]:
        raise ValueError(f"Source image changed: {case['id']}")


def controlled_case(style, directory):
    """Draw fictional content and derive truth boxes from the drawing, not OCR."""
    case = {
        "id": f"controlled-{style}",
        "file": f"controlled-{style}.png",
        "type": f"Synthetic {style} font fixture; not real handwriting",
        "phi": [],
        "clinical": [],
    }
    # Adjacent PHI/clinical spans exercise boundary handling on the same line.
    # These are fictional test strings, not treatment recommendations.
    rows = [
        [("Patient name: ", None), ("Anika Rao", "NAME"), (" reports mild cough.", "clinical")],
        [
            ("Relative: ", None),
            ("Ishan Rao", "NAME"),
            ("; ", None),
            ("Plan: rest and hydration.", "clinical"),
        ],
        [
            ("Employer: ", None),
            ("Northstar Studio", "NAME"),
            ("; ", None),
            ("Diagnosis: viral illness.", "clinical"),
        ],
        [
            ("Address: ", None),
            ("18 Cedar Lane", "GEOGRAPHIC"),
            (", ", None),
            ("Springfield", "GEOGRAPHIC"),
            (", ", None),
            ("Illinois", "clinical"),
            (" ", None),
            ("62704", "GEOGRAPHIC"),
        ],
        [("DOB: ", None), ("14/03/1987", "DATE"), ("   BP: 120/80 HR: 72 SpO2: 98%", "clinical")],
        [("Phone: ", None), ("+1 (202) 555-0187", "PHONE")],
        [
            ("Appointment: ", None),
            ("23 October 2026", "DATE"),
            ("; ", None),
            ("Notes: No known allergies.", "clinical"),
        ],
        [("Amoxicillin 500 mg; take one capsule twice daily.", "clinical")],
        [("TSH 1.137 (0.35-5.50); WBC 6660, 11900; Year: 2026", "clinical")],
    ]
    image = Image.new("RGB", (1900, 1050), "white")
    draw = ImageDraw.Draw(image)
    draw.text((60, 25), f"FICTIONAL TEST DOCUMENT / {style}", font=font(28), fill="black")
    for row_index, row in enumerate(rows):
        x, y = 60.0, 110 + row_index * 96
        for text, kind in row:
            script = style == "script" or (style == "mixed" and kind in {"NAME", "DATE"})
            face = font(32, handwritten=script)
            box = list(draw.textbbox((x, y), text, font=face))
            draw.text((x, y), text, font=face, fill="#163959" if script else "#202020")
            if kind:
                group = "clinical" if kind == "clinical" else "phi"
                # Tight ink bounds exclude whitespace where mask padding is harmless.
                region = image.crop(box).convert("L")
                ink = region.point(lambda value: 255 if value < 170 else 0).getbbox()
                if ink:
                    bounds = [
                        int(box[0] + ink[0]),
                        int(box[1] + ink[1]),
                        int(box[0] + ink[2]),
                        int(box[1] + ink[3]),
                    ]
                    case[group].append({"label": text.strip(), "box": bounds, "kind": kind})
            x += draw.textlength(text, font=face)
    image.save(directory / case["file"])
    return case


def measure(case, source, output):
    if source.size != output.size:
        raise ValueError("Export dimensions differ from the annotated source")
    for entry in case["phi"] + case["clinical"]:
        x0, y0, x1, y1 = entry["box"]
        if not (0 <= x0 < x1 <= source.width and 0 <= y0 < y1 <= source.height):
            raise ValueError(f"Annotation outside image: {case['id']} / {entry['label']}")
    truth = np.asarray(source.convert("RGB"))
    actual = np.asarray(output.convert("RGB"))
    phi, clinical = [], []
    for entry in case["phi"]:
        x0, y0, x1, y1 = entry["box"]
        # Count dark source pixels in independently annotated identifier boxes.
        # Background texture and anti-aliasing make this an approximation, not
        # proof that all handwriting strokes anywhere in the page were found.
        ink = truth[y0:y1, x0:x1].mean(axis=2) < 170
        opaque = np.all(actual[y0:y1, x0:x1] == 0, axis=2)
        pixels = int(ink.sum())
        covered = int((ink & opaque).sum())
        fraction = covered / pixels if pixels else 0
        phi.append(
            {
                "label": entry["label"],
                "ink_pixels": pixels,
                "masked_ink_pixels": covered,
                "coverage": round(fraction, 6),
                "pass": pixels > 0 and fraction >= 0.995,
            }
        )
    for entry in case["clinical"]:
        x0, y0, x1, y1 = entry["box"]
        changed = np.any(truth[y0:y1, x0:x1] != actual[y0:y1, x0:x1], axis=2)
        clinical.append(
            {
                "label": entry["label"],
                "changed_pixels": int(changed.sum()),
                "pass": not bool(changed.any()),
            }
        )
    return {"phi": phi, "clinical": clinical}


def patient_role_case(style, directory):
    """Fictional patient + clinician sheet; ink truth comes from rendering."""
    case = {
        "id": f"patient-roles-{style}",
        "file": f"patient-roles-{style}.png",
        "type": f"Synthetic {style} patient/provider role fixture",
        "phi": [],
        "clinical": [],
    }
    rows = [
        [("DR. (MRS.) Maya Shah", "clinical")],
        [("B.A.M.S. Registration: 678901", "clinical")],
        [("Cedar Clinic", "clinical")],
        [("18 Cedar Road, Boston, MA 02108", "clinical")],
        [("Phone: +1 (202) 555-0199", "clinical")],
        [("Patient name: ", None), ("Anika Rao", "NAME")],
        [("DOB: ", None), ("14/03/1987", "DATE")],
        [
            ("Address: ", None),
            ("23 Maple Lane", "GEOGRAPHIC"),
            (", ", None),
            ("Springfield", "GEOGRAPHIC"),
            (", ", None),
            ("Illinois", "clinical"),
            (" ", None),
            ("62704", "GEOGRAPHIC"),
        ],
        [("Phone: ", None), ("+1 (202) 555-0187", "PHONE")],
        [("SSN: ", None), ("123-45-6789", "SSN")],
        [("MRN: ", None), ("AB123456", "IDENTIFIER")],
        [("Height: 170 cm    Weight: 70 kg    BP: 120/80", "clinical")],
        [("Diagnosis: Dengue Fever. Rest for 15 days.", "clinical")],
        [("Medication: Acetaminophen 500 mg", "clinical")],
    ]
    image = Image.new("RGB", (1900, 1590), "white")
    draw = ImageDraw.Draw(image)
    draw.text((60, 25), "FICTIONAL PATIENT / CLINICIAN TEST", font=font(28), fill="black")
    for row_index, row in enumerate(rows):
        x, y = 60.0, 100 + row_index * 100
        for text, kind in row:
            script = style == "mixed" and kind in {"NAME", "DATE", "SSN", "IDENTIFIER"}
            face = font(34, handwritten=script)
            box = list(draw.textbbox((x, y), text, font=face))
            draw.text((x, y), text, font=face, fill="#163959" if script else "#202020")
            if kind:
                ink = image.crop(box).convert("L").point(lambda v: 255 if v < 170 else 0).getbbox()
                if ink:
                    group = "clinical" if kind == "clinical" else "phi"
                    case[group].append(
                        {
                            "label": text.strip(),
                            "kind": kind,
                            "box": [
                                int(box[0] + ink[0]),
                                int(box[1] + ink[1]),
                                int(box[0] + ink[2]),
                                int(box[1] + ink[3]),
                            ],
                        }
                    )
            x += draw.textlength(text, font=face)
    image.save(directory / case["file"])
    return case


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--model", choices=["small", "medium", "tiny"], default="small")
    parser.add_argument("--api", help="Exercise the live REST API, e.g. http://127.0.0.1:8000")
    parser.add_argument("--trocr-model", help="TrOCR checkpoint name or local directory")
    parser.add_argument(
        "--no-handwriting", action="store_true", help="Check PP-OCR plus layout only"
    )
    parser.add_argument("--output", type=Path, help="Separate directory for this run's artifacts")
    parser.add_argument("--score-existing", type=Path, help="Score saved baseline JSON/PNG outputs")
    args = parser.parse_args()
    root = ROOT / ".runtime" / "evaluation"
    inputs = root / "input"
    outputs = args.output or root / ("api" if args.api else f"evaluated-{args.model}")
    inputs.mkdir(parents=True, exist_ok=True)
    outputs.mkdir(parents=True, exist_ok=True)
    cases = json.loads((ROOT / "scripts/evaluation_cases.json").read_text())["cases"]
    for case in cases:
        fetch(case, inputs / case["file"])
    if not args.score_existing:
        cases += [controlled_case(style, inputs) for style in ("printed", "mixed", "script")]
        cases += [patient_role_case(style, inputs) for style in ("printed", "mixed")]
    # Under the current user-selected policy every date must be pixel-identical.
    # Keep date annotations: move them to preservation checks rather than simply
    # removing them from evaluation.
    for case in cases:
        dates = [
            entry
            for entry in case["phi"]
            if entry.get("kind") == "DATE" or entry["label"] == "visit date"
        ]
        case["phi"] = [entry for entry in case["phi"] if entry not in dates]
        case["clinical"].extend(dates)
    settings = Settings(model_size=args.model)
    if args.trocr_model:
        settings = replace(settings, trocr_model=args.trocr_model)
    if args.no_handwriting:
        settings = replace(settings, refine_handwriting=False)
    pipeline = None if args.api or args.score_existing else load_pipeline(settings)
    results = []
    for case in cases:
        path = inputs / case["file"]
        if args.score_existing:
            saved = args.score_existing / (path.stem + ".json")
            result = json.loads(saved.read_text())
            output = Image.open(saved.with_suffix(".png"))
        else:
            if args.api:
                response = httpx.post(
                    args.api.rstrip("/") + "/api/process",
                    files={"files": (path.name, path.read_bytes())},
                    timeout=180,
                )
                response.raise_for_status()
                result = response.json()["documents"][0]
            else:
                result = pipeline.process(path.read_bytes(), path.name).model_dump()
            encoded = result.pop("masked_image_base64")
            if not encoded:
                raise RuntimeError(f"No output for {case['id']}")
            data = base64.b64decode(encoded)
            output = Image.open(BytesIO(data))
            (outputs / (path.stem + ".png")).write_bytes(data)
            (outputs / (path.stem + ".json")).write_text(json.dumps(result, indent=2))
        metrics = measure(case, decode_image(path.read_bytes(), settings), output)
        unreadable = case.get("expected_unreadable", False)
        passed = not unreadable and all(x["pass"] for group in metrics.values() for x in group)
        results.append(
            {
                "id": case["id"],
                "type": case["type"],
                "pass": passed,
                "unreadable": unreadable,
                "status": result["status"],
                "processing_ms": result["processing_ms"],
                "warnings": result["warnings"],
                **metrics,
            }
        )
        print(
            f"{case['id']}: {'UNREADABLE' if unreadable else 'PASS' if passed else 'FAIL'} "
            f"({result['processing_ms']} ms)",
            flush=True,
        )
    report = {
        "model": pipeline.name if pipeline else args.model,
        "handwriting_enabled": settings.refine_handwriting,
        "trocr_model": settings.trocr_model if settings.refine_handwriting else None,
        "mode": "api" if args.api else "local",
        "date_policy": "preserve all dates, including DOB",
        "phi_coverage_threshold": 0.995,
        "ink_threshold": 170,
        "clinical_requirement": "zero changed pixels within annotated clinical/provider/date boxes",
        "results": results,
    }
    report_path = (args.score_existing or outputs) / "metrics.json"
    report_path.write_text(json.dumps(report, indent=2), encoding="utf-8")
    print(report_path)
    # A known unreadable sample must be visibly flagged and remains a failed
    # de-identification case. Do not count a warning as a masking success.
    if any(not r["pass"] and not r["unreadable"] for r in results):
        raise SystemExit(1)
    if any(r["unreadable"] and r["status"] != "needs_review" for r in results):
        raise SystemExit(1)


if __name__ == "__main__":
    main()
