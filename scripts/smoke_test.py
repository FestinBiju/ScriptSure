"""Exercise the real OCR model on the fictional bundled document."""

import argparse
import base64
import json
import sys
from dataclasses import replace
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))

from app.config import Settings  # noqa: E402
from app.pipeline import load_pipeline  # noqa: E402


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--trocr-model", help="TrOCR checkpoint name or local directory")
    parser.add_argument(
        "--no-handwriting", action="store_true", help="Check PP-OCR plus layout only"
    )
    args = parser.parse_args()
    settings = Settings()
    if args.trocr_model:
        settings = replace(settings, trocr_model=args.trocr_model)
    if args.no_handwriting:
        settings = replace(settings, refine_handwriting=False)
    pipeline = load_pipeline(settings)
    data = (ROOT / "frontend/assets/example.png").read_bytes()
    timings = []
    for _ in range(2):
        result = pipeline.process(data, "example.png")
        timings.append(result.processing_ms)
    for value in [
        "Alex Morgan",
        "Jamie Morgan",
        "Northstar Studio",
        "Springfield",
        "62704",
        "555-0187",
    ]:
        assert value in result.extracted_text, f"OCR missed the fixture value: {value}"
        assert value not in result.masked_text, f"PHI was not masked: {value}"
    for value in [
        "Patient name:",
        "DOB:",
        "Employer:",
        "Illinois",
        "14/03/1987",
        "23 October 2026",
        "Rest and maintain hydration.",
    ]:
        assert value in result.masked_text, f"Non-PHI text was removed: {value}"
    assert {entity.kind for entity in result.entities} == {"NAME", "GEOGRAPHIC", "PHONE"}
    output = ROOT / ".runtime"
    output.mkdir(exist_ok=True)
    (output / "example-masked.png").write_bytes(base64.b64decode(result.masked_image_base64))
    report = {
        "model": pipeline.name,
        "processing_ms": timings,
        "phi_items": len(result.entities),
        "image_masks": len(result.regions),
        "warnings": result.warnings,
        "fixture": "Fictional printed text with a script font, not real handwriting",
    }
    (output / "smoke-report.json").write_text(json.dumps(report, indent=2), encoding="utf-8")
    print(json.dumps(report, indent=2))


if __name__ == "__main__":
    main()
