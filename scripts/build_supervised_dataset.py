"""Build local paired PHI training data from manually reviewed polygon annotations.

No OCR, network requests, or generative image edits are used. Input images remain
pixel-aligned with the masks. The spec contains locations/roles, never PHI text.
"""

from __future__ import annotations

import argparse
import hashlib
import html
import itertools
import json
import random
import shutil
from collections import Counter, defaultdict
from pathlib import Path
from zipfile import ZIP_DEFLATED, ZipFile

import numpy as np
from PIL import Image, ImageDraw, ImageOps


def write_json(path: Path, value: object) -> None:
    path.write_text(json.dumps(value, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def raster_polygon(size: tuple[int, int], vertices: list[list[int]]) -> Image.Image:
    mask = Image.new("L", size, 0)
    ImageDraw.Draw(mask).polygon([tuple(p) for p in vertices], fill=255)
    return mask


def coco_rle(mask: np.ndarray) -> dict:
    """Uncompressed COCO RLE, including the initial zero run, in column order."""
    flat = mask.astype(np.uint8).ravel(order="F")
    boundaries = np.flatnonzero(np.diff(flat)) + 1
    runs = np.diff(np.concatenate(([0], boundaries, [flat.size]))).tolist()
    if flat[0]:
        runs.insert(0, 0)
    return {"size": list(mask.shape), "counts": runs}


def choose_test_groups(documents: list[dict], fraction: float, seed: int) -> set[str]:
    counts = Counter(d["patient_group"] for d in documents)
    groups = sorted(counts)
    if not 2 <= len(groups) <= 16:
        raise ValueError("This small-dataset splitter supports 2 to 16 patient groups.")
    candidates = []
    for n in range(1, len(groups)):
        for subset in itertools.combinations(groups, n):
            image_error = abs(sum(counts[g] for g in subset) / len(documents) - fraction)
            group_error = abs(n / len(groups) - fraction)
            candidates.append(((image_error, group_error), subset))
    best = min(score for score, _ in candidates)
    tied = [subset for score, subset in candidates if score == best]
    return set(random.Random(seed).choice(tied))


def build(source: Path, spec_path: Path, output: Path) -> None:
    if output.exists():
        raise FileExistsError(f"Refusing to overwrite an existing dataset: {output}")
    archive = output.parent / f"{output.name}_redacted.zip"
    if archive.exists():
        raise FileExistsError(f"Refusing to overwrite an existing archive: {archive}")
    spec = json.loads(spec_path.read_text(encoding="utf-8-sig"))
    docs = spec["documents"]
    categories = spec["categories"]
    category_ids = {c["name"]: c["id"] for c in categories}
    if len(category_ids) != len(categories) or len(set(category_ids.values())) != len(categories):
        raise ValueError("Category names and IDs must be unique.")
    if any(not 1 <= value <= 254 for value in category_ids.values()):
        raise ValueError("Class mask values must be 1..254; 0 is background.")
    if len({d["id"] for d in docs}) != len(docs):
        raise ValueError("Document IDs must be unique.")
    # Resolve paths and validate all geometry before creating the dataset.
    sources = {}
    source_hashes = set()
    source_root = source.resolve()
    for d in docs:
        path = (source_root / d["source_filename"]).resolve()
        if path.parent != source_root:
            raise ValueError("Source files must be direct children of the selected source folder.")
        digest = sha256(path)
        if digest in source_hashes:
            raise ValueError("Duplicate source image detected.")
        source_hashes.add(digest)
        with Image.open(path) as opened:
            im = ImageOps.exif_transpose(opened).convert("RGB")
            if list(im.size) != d["size"]:
                raise ValueError(f"Source dimensions changed for {d['id']}.")
        for region in d["regions"] + d.get("preserve_regions", []):
            vertices = region["polygon"]
            if len(vertices) < 3 or any(
                not (
                    isinstance(x, int)
                    and isinstance(y, int)
                    and 0 <= x < im.width
                    and 0 <= y < im.height
                )
                for x, y in vertices
            ):
                raise ValueError(f"Invalid polygon in {d['id']}.")
            if "category" in region and region["category"] not in category_ids:
                raise ValueError(f"Unknown category in {d['id']}.")
        sources[d["id"]] = (path, digest)
    test_groups = choose_test_groups(docs, spec["test_fraction"], spec["split_seed"])
    output.mkdir(parents=True)
    for split in ("train", "test"):
        for kind in ("images", "masks", "class_masks", "ignore_masks", "annotations"):
            (output / split / kind).mkdir(parents=True)
        (output / "restricted_inputs" / split).mkdir(parents=True)
    (output / "restricted_inputs" / "source_files").mkdir()
    (output / "preview").mkdir()
    manifest = []
    source_index = []
    verification = []
    class_counts = defaultdict(Counter)
    coco = {
        split: {
            "info": {"description": spec["description"], "version": spec["version"]},
            "images": [],
            "annotations": [],
            "categories": categories,
        }
        for split in ("train", "test")
    }
    global_annotation_id = 0
    preview_cards = []
    for image_id, d in enumerate(docs, 1):
        doc_id = d["id"]
        split = "test" if d["patient_group"] in test_groups else "train"
        path, source_hash = sources[doc_id]
        with Image.open(path) as opened:
            decoded = ImageOps.exif_transpose(opened).convert("RGB")
            # A fresh image omits EXIF, comments, thumbnails and other source metadata.
            im = Image.new("RGB", decoded.size)
            im.paste(decoded)
        original = np.asarray(im)
        combined = np.zeros((im.height, im.width), dtype=np.uint8)
        classes = np.zeros_like(combined)
        ignore = np.zeros_like(combined)
        regions = []
        for region_id, r in enumerate(d["regions"], 1):
            region_image = raster_polygon(im.size, r["polygon"])
            pixels = np.asarray(region_image) > 0
            if not pixels.any():
                raise ValueError(f"Empty region in {doc_id}.")
            cat_id = category_ids[r["category"]]
            if ((classes != 0) & (classes != cat_id) & pixels).any():
                raise ValueError(f"Conflicting class overlap in {doc_id}.")
            combined[pixels] = 255
            classes[pixels] = cat_id
            if r.get("uncertain"):
                ignore[pixels] = 255
            x0, y0, x1, y1 = region_image.getbbox()
            area = int(pixels.sum())
            rendered = dict(
                r, id=region_id, category_id=cat_id, bbox_xyxy=[x0, y0, x1, y1], area_pixels=area
            )
            regions.append(rendered)
            class_counts[split][r["category"]] += 1
            global_annotation_id += 1
            coco[split]["annotations"].append(
                {
                    "id": global_annotation_id,
                    "image_id": image_id,
                    "category_id": cat_id,
                    "segmentation": coco_rle(pixels),
                    "area": area,
                    "bbox": [x0, y0, x1 - x0, y1 - y0],
                    "iscrowd": 0,
                    "ignore": int(r.get("uncertain", False)),
                    "attributes": {k: v for k, v in r.items() if k not in ("polygon", "category")},
                }
            )
        for keep in d.get("preserve_regions", []):
            pixels = np.asarray(raster_polygon(im.size, keep["polygon"])) > 0
            if (combined[pixels] != 0).any():
                raise ValueError(f"Mask overlaps protected {keep['role']} in {doc_id}.")
        masked = original.copy()
        masked[combined > 0] = 0
        input_rel = f"restricted_inputs/{split}/{doc_id}.png"
        output_rel = f"{split}/images/{doc_id}.png"
        mask_rel = f"{split}/masks/{doc_id}.png"
        class_rel = f"{split}/class_masks/{doc_id}.png"
        ignore_rel = f"{split}/ignore_masks/{doc_id}.png"
        annotation_rel = f"{split}/annotations/{doc_id}.json"
        im.save(output / input_rel)
        Image.fromarray(masked).save(output / output_rel)
        Image.fromarray(combined).save(output / mask_rel)
        Image.fromarray(classes).save(output / class_rel)
        Image.fromarray(ignore).save(output / ignore_rel)
        original_copy = (
            output / "restricted_inputs" / "source_files" / f"{doc_id}{path.suffix.lower()}"
        )
        shutil.copyfile(path, original_copy)
        write_json(
            output / annotation_rel,
            {
                "schema_version": "1.0",
                "id": doc_id,
                "patient_group": d["patient_group"],
                "split": split,
                "size": d["size"],
                "document_type": d["document_type"],
                "coordinate_system": "oriented pixels; origin top-left; bbox end exclusive",
                "annotation_method": "assistant visual annotation; polygons; no PHI transcription",
                "regions": regions,
                "preserve_regions": d.get("preserve_regions", []),
                "notes": d.get("notes", []),
            },
        )
        manifest.append(
            {
                "id": doc_id,
                "patient_group": d["patient_group"],
                "split": split,
                "document_type": d["document_type"],
                "width": im.width,
                "height": im.height,
                "input_path": input_rel,
                "redacted_path": output_rel,
                "mask_path": mask_rel,
                "class_mask_path": class_rel,
                "annotation_path": annotation_rel,
                "ignore_mask_path": ignore_rel,
                "region_count": len(regions),
                "masked_pixels": int((combined > 0).sum()),
                "redacted_sha256": sha256(output / output_rel),
                "mask_sha256": sha256(output / mask_rel),
            }
        )
        source_index.append(
            {
                "id": doc_id,
                "source_filename": path.name,
                "source_sha256": source_hash,
                "source_copy_path": original_copy.relative_to(output).as_posix(),
                "input_path": input_rel,
                "input_sha256": sha256(output / input_rel),
            }
        )
        coco[split]["images"].append(
            {
                "id": image_id,
                "file_name": input_rel,
                "width": im.width,
                "height": im.height,
                "patient_group": d["patient_group"],
                "redacted_file_name": output_rel,
            }
        )
        # Verify files after encoding, not just the in-memory arrays.
        with Image.open(output / output_rel) as check:
            encoded = np.asarray(check)
            assert not check.getexif() and not check.info
        with Image.open(output / mask_rel) as check:
            encoded_mask = np.asarray(check)
        with Image.open(output / class_rel) as check:
            encoded_classes = np.asarray(check)
        with Image.open(output / ignore_rel) as check:
            encoded_ignore = np.asarray(check)
        assert set(np.unique(encoded_mask)).issubset({0, 255})
        assert np.array_equal(encoded_mask, combined)
        assert np.array_equal(encoded_classes > 0, combined > 0)
        assert np.array_equal(encoded_ignore, ignore)
        assert not ((encoded_ignore > 0) & (combined == 0)).any()
        assert np.all(encoded[combined > 0] == 0)
        assert np.array_equal(encoded[combined == 0], original[combined == 0])
        assert sha256(path) == source_hash == sha256(original_copy)
        verification.append(
            {
                "id": doc_id,
                "dimensions_unchanged": True,
                "mask_alignment_exact": True,
                "all_masked_pixels_opaque_black": True,
                "all_unmasked_pixels_unchanged": True,
                "source_unchanged": True,
                "redacted_metadata_removed": True,
                "protected_regions_verified": len(d.get("preserve_regions", [])),
            }
        )
        thumb = Image.fromarray(masked)
        thumb.thumbnail((300, 390))
        card = Image.new("RGB", (322, 430), "#edf2f7")
        draw = ImageDraw.Draw(card)
        draw.text((12, 9), f"{doc_id} | {split} | {d['patient_group']}", fill="#17243a")
        card.paste(thumb, ((322 - thumb.width) // 2, 34))
        preview_cards.append(card)
    train_groups = {m["patient_group"] for m in manifest if m["split"] == "train"}
    assert train_groups.isdisjoint(test_groups)
    assert len(manifest) == len(docs)
    for split in ("train", "test"):
        write_json(output / split / "annotations.coco.json", coco[split])
    manifest_text = "".join(json.dumps(m) + "\n" for m in manifest)
    (output / "manifest.jsonl").write_text(manifest_text, encoding="utf-8")
    write_json(output / "restricted_inputs" / "source_index.json", source_index)
    write_json(output / "restricted_inputs" / "annotation_spec.json", spec)
    write_json(output / "categories.json", categories)
    write_json(output / "masking_policy.json", spec["policy"])
    summary = {
        "dataset": output.name,
        "version": spec["version"],
        "images": len(docs),
        "patient_groups": len(train_groups | test_groups),
        "split_method": "whole-patient subsets; closest image ratio then patient ratio",
        "requested_test_fraction": spec["test_fraction"],
        "tie_break_seed": spec["split_seed"],
        "splits": {
            s: {
                "images": sum(m["split"] == s for m in manifest),
                "patient_groups": sorted({m["patient_group"] for m in manifest if m["split"] == s}),
                "region_counts": dict(class_counts[s]),
            }
            for s in ("train", "test")
        },
        "total_regions": sum(m["region_count"] for m in manifest),
        "uncertain_regions_excluded_from_loss": sum(
            bool(r.get("uncertain")) for d in docs for r in d["regions"]
        ),
        "cross_split_patient_overlap": [],
        "exact_source_duplicates": 0,
        "review_status": "assistant visually reviewed; independent human review not yet recorded",
    }
    write_json(output / "dataset_summary.json", summary)
    write_json(
        output / "verification.json",
        {"status": "passed", "checks": verification, "patient_overlap": [], "source_duplicates": 0},
    )
    sheet = Image.new("RGB", (322 * 5, 430 * 2), "white")
    for i, card in enumerate(preview_cards):
        sheet.paste(card, ((i % 5) * 322, (i // 5) * 430))
    sheet.save(output / "preview" / "contact_sheet.png")
    cards = "\n".join(
        f"<article><h2>{html.escape(m['id'])} · {m['split']} · {m['patient_group']}</h2>"
        f"<p>{html.escape(m['document_type'])} · {m['region_count']} masks</p>"
        f'<a href="{m["redacted_path"]}"><img src="{m["redacted_path"]}" loading="lazy"></a>'
        f'<p><a href="{m["mask_path"]}">Binary mask</a> · '
        f'<a href="{m["annotation_path"]}">Region annotations</a></p></article>'
        for m in manifest
    )
    (output / "review.html").write_text(
        '<!doctype html><html lang="en"><meta charset="utf-8"><title>PHI dataset review</title>'
        '<meta name="viewport" content="width=device-width, initial-scale=1">'
        "<style>body{font:16px system-ui;background:#edf2f7;color:#17243a;margin:28px}"
        "main{display:grid;grid-template-columns:repeat(auto-fit,minmax(300px,1fr));gap:24px}"
        "article{background:white;padding:20px;border-radius:12px}img{width:100%;height:auto}"
        "h1{font-size:28px}h2{font-size:18px}p{line-height:1.5}a{color:#17568a}</style>"
        "<h1>PHI dataset · 10 documents</h1><p>8 train / 2 test. Split by patient. "
        "Click a redacted image to inspect it at full resolution. "
        "Originals are in restricted_inputs.</p>"
        f"<main>{cards}</main></html>",
        encoding="utf-8",
    )
    (output / "restricted_inputs" / "READ_ME_SENSITIVE.txt").write_text(
        "CONTAINS UNMASKED PATIENT INFORMATION. This folder is a labeling convention, not an ACL.\n"
        "train/ and test/ contain pixel-aligned original inputs for supervised training.\n"
        "source_files/ retains byte-identical originals under neutral filenames.\n"
        "source_index.json maps originals for local traceability.\n"
        "These files are omitted from the redacted ZIP.\n",
        encoding="utf-8",
    )
    readme = f"""# Handwritten PHI dataset, version {spec["version"]}

Created 2026-10-23 from the 10 user-supplied photographs. This is a small supervised
annotation seed, with 8 training images (3 patients) and 2 test images (1 patient).
Pages were grouped using matching patient headers/record identifiers and document
continuity, including reverse-side show-through. No patient occurs in both splits.
The two-page bill/biometry group is held out. This is a patient-disjoint test,
not an independent institution/layout test or a statistically reliable benchmark.

## Files and training

- `train/images/` and `test/images/`: flattened, opaque-black redacted PNGs.
- `train/masks/` and `test/masks/`: 8-bit binary masks, **255 = redact**, **0 = keep**.
- `train/class_masks/` and `test/class_masks/`: 0 = background, IDs in categories.json.
- `train/ignore_masks/` and `test/ignore_masks/`: 255 = uncertain region to exclude
  from training loss and metrics until reviewed; 0 = usable pixel.
- `train/annotations/` and `test/annotations/`: padded polygons, boxes, roles and notes.
- `train/annotations.coco.json` and `test/annotations.coco.json`: COCO boxes and exact
  uncompressed RLE segmentations. Image paths are relative to the dataset root and
  point to the original inputs in restricted_inputs.
- `restricted_inputs/train/` and `restricted_inputs/test/`: unmasked, oriented RGB
  inputs. These contain PHI; the folder name does not enforce access restrictions.
- `restricted_inputs/source_files/`: byte-identical originals, renamed neutrally.
- `manifest.jsonl`: one row per matched input/mask/redacted-output/annotation pair.
- `review.html` and `preview/contact_sheet.png`: redacted visual review artifacts.
- `verification.json`: encoded-pixel checks and hospital/provider preservation checks.

For segmentation, use the **unmasked input** as X and `masks/` (binary) or
`class_masks/` (multiclass) as y. For image-to-image redaction, use the unmasked input
and the matching redacted image. **Redacted images alone do not teach PHI detection.**
Exclude pixels where `ignore_masks/` is 255. The two uncertain regions are still
blacked out conservatively in redacted outputs. COCO marks them with `ignore: 1`
and `attributes.uncertain: true`; explicitly filter/ignore these regions if your
training loader does not honor that flag.
Apply every geometric augmentation jointly to input and mask; use nearest-neighbor
interpolation for masks. Augment only training data after splitting. Keep test data
out of training and tuning. There is no separate validation set because only four
patient groups are available; add more patients before selecting model settings.

## Masking policy

Mask patient/relative names, patient record IDs, residential addresses, patient phone
numbers, patient-linked invoice/receipt numbers, dates and times (including DOB,
encounter, surgery, admission, measurement, billing, handwritten dates, and visible
reverse-side copies). Whole date strings, including the year, are masked.
Names are labeled by role; the same rule applies to faint show-through.

Preserve hospital names, addresses, phones, email, websites, logos and business tax
numbers; clinician/staff names, signatures and registration numbers; clinical text,
test results, medications, age under 90, sex, and durations. Retain generic form labels,
form/version numbers and unrelated business contact text on the background bag.
The circled handwritten mark on the bill and a faint time-like header mark on the
anaesthesia record are conservatively masked, with uncertainty recorded in their
annotations and ignore masks. Five training classes (NAME, IDENTIFIER, ADDRESS,
PHONE, DATE_TIME) are represented in both splits. Patient/family/billing roles are
retained as attributes rather than creating categories absent from training.

The dataset masks dates/times at the user's request. The existing application's
date-retaining policy was not changed. Policies are intentionally different.

## Quality and limits

Annotation method: assistant visual review of all ten photos, including enlarged and
mirrored inspection crops. There has not yet been independent human adjudication.
Polygons include padding. A few reverse-side identifiers overlap foreground clinical
ink; those pixels are necessarily obscured and the affected regions are flagged.
Unmasked pixels are exactly equal to the oriented source decode. All masked pixels
are RGB (0,0,0), without transparency. No source EXIF or thumbnails are in output PNGs.
All listed hospital/provider preservation regions were checked for zero overlap.
No literal patient text is stored in exported labels or neutral filenames.

There are {summary["total_regions"]} annotated regions. Verification confirms no exact input
duplicates, no patient-group overlap, matching dimensions, mask alignment and unchanged
source files. These checks prove rendering consistency, not that every possible
identifier has been discovered. Review faint/ambiguous handwriting before wider reuse.
This is not certification of a de-identification standard. The category distinction
between patient and provider identities follows the examples in
[HHS de-identification guidance](https://www.hhs.gov/hipaa/for-professionals/special-topics/de-identification/index.html).

## Reproduce

The generic builder is `scripts/build_supervised_dataset.py` in the project. It needs
Pillow and NumPy (already in the backend environment). Pass `--source` with the original
folder, `--spec` with restricted_inputs/annotation_spec.json, and `--output` with a new
folder. It refuses to overwrite existing outputs. The split minimizes deviation from
20% test images, then from 20% patient groups; seed {spec["split_seed"]} breaks exact ties.
At this sample size the result is 80/20 by image and 75/25 by patient.

The sibling `_redacted.zip` omits restricted_inputs, source mappings and COCO files
that point to originals. It contains redacted images, masks, annotations and a
redacted-only manifest. It is for inspecting/transferring those artifacts, not for
training a detector without original inputs.
"""
    (output / "README.md").write_text(readme, encoding="utf-8")
    with ZipFile(archive, "w", compression=ZIP_DEFLATED, compresslevel=6) as z:
        for p in sorted(output.rglob("*")):
            if not p.is_file():
                continue
            rel = p.relative_to(output)
            if rel.parts[0] == "restricted_inputs" or p.name == "annotations.coco.json":
                continue
            if rel.as_posix() == "manifest.jsonl":
                public_manifest = [dict(m) for m in manifest]
                for m in public_manifest:
                    del m["input_path"]
                z.writestr(rel.as_posix(), "".join(json.dumps(m) + "\n" for m in public_manifest))
            else:
                z.write(p, rel.as_posix())
        z.writestr(
            "REDACTED_EXPORT.txt", "Unmasked originals are deliberately absent from this archive.\n"
        )
    with ZipFile(archive) as z:
        assert not any("restricted_inputs/" in name for name in z.namelist())
        assert z.testzip() is None
    print(
        json.dumps(
            {
                "output": str(output.resolve()),
                "redacted_archive": str(archive.resolve()),
                "summary": summary,
            },
            indent=2,
        )
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source", type=Path, required=True)
    parser.add_argument("--spec", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    build(args.source, args.spec, args.output)
