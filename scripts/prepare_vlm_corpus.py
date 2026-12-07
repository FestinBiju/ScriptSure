"""Create a policy-matched development view of existing local mask annotations.

Does not invent line transcriptions or promote previously reviewed data to a test set.
"""

import argparse
import json
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))

from app.evaluation import EvaluationCorpus  # noqa: E402


def preservation_role(region):
    # Source tags can describe titles, clinical content, or background objects.
    # Preserve an explicit supported role; do not call every preserved area a provider.
    role = region.get("role", "unknown")
    return role if role in {"patient", "relative", "provider", "clinical", "unknown"} else "unknown"


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("dataset", type=Path)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    if args.output.exists():
        parser.error("Output exists; preserve previous corpus manifests")
    pages = []
    for line in (args.dataset / "manifest.jsonl").read_text().splitlines():
        row = json.loads(line)
        original = json.loads((args.dataset / row["annotation_path"]).read_text())
        annotations = []
        for index, region in enumerate(original["regions"]):
            annotations.append(
                {
                    "id": f"phi-{index}",
                    "polygon": region["polygon"],
                    "kind": region["category"],
                    "role": "patient",
                    "action": "ignore" if region.get("supervision") == "ignore" else "mask",
                }
            )
        for index, region in enumerate(original.get("preserve_regions", [])):
            annotations.append(
                {
                    "id": f"preserve-{index}",
                    "polygon": region["polygon"],
                    "kind": "TEXT",
                    "role": preservation_role(region),
                    "action": "preserve",
                }
            )
        pages.append(
            {
                "id": row["id"],
                "patient_group": row["patient_group"],
                "split": "development",
                "image": os.path.relpath(
                    (args.dataset / row["input_path"]).resolve(), args.output.parent.resolve()
                ),
                "width": row["width"],
                "height": row["height"],
                "provenance": "real",
                "previously_used_for_development": True,
                "independently_reviewed": False,
                "lines": None,
                "annotations": annotations,
                "exhaustive_phi": False,
            }
        )
    corpus = EvaluationCorpus(policy="application-preserve-dates", pages=pages)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(corpus.model_dump_json(indent=2), encoding="utf-8")
    print(f"Created development-only corpus: {len(pages)} pages; no OCR transcription truth")


if __name__ == "__main__":
    main()
