"""Independent annotation contracts and explicit, policy-matched error measurements."""

from typing import Literal

import numpy as np
from PIL import Image, ImageDraw
from pydantic import BaseModel, ConfigDict, Field, model_validator

from .geometry import polygon_iou, validated_polygon

Policy = Literal["application-preserve-dates", "dataset-mask-dates"]


class Annotation(BaseModel):
    model_config = ConfigDict(extra="forbid")
    id: str
    polygon: list[list[float]]
    kind: str
    role: Literal["patient", "relative", "provider", "clinical", "unknown"] = "unknown"
    action: Literal["mask", "preserve", "ignore"]


class ReferenceLine(BaseModel):
    model_config = ConfigDict(extra="forbid")
    id: str
    polygon: list[list[float]]
    text: str | None = None
    writing: Literal["printed", "handwritten", "mixed", "unknown"] = "unknown"


class EvaluationPage(BaseModel):
    model_config = ConfigDict(extra="forbid")
    id: str = Field(pattern=r"^[A-Za-z0-9_-]+$")
    image: str
    width: int = Field(gt=0)
    height: int = Field(gt=0)
    patient_group: str
    split: Literal["development", "validation", "test"]
    provenance: Literal["real", "synthetic"]
    independently_reviewed: bool = False
    previously_used_for_development: bool = False
    writer_group: str | None = None
    template_group: str | None = None
    institution_group: str | None = None
    lines: list[ReferenceLine] | None = None
    annotations: list[Annotation] = Field(default_factory=list)
    exhaustive_phi: bool = False

    @model_validator(mode="after")
    def valid_geometry(self):
        for group in (self.lines or [], self.annotations):
            ids = [item.id for item in group]
            if len(set(ids)) != len(ids):
                raise ValueError("Duplicate annotation IDs")
            for item in group:
                points = validated_polygon(
                    item.polygon,
                    (self.width, self.height),
                    quadrilateral=isinstance(item, ReferenceLine),
                )
                if (
                    np.any(points < 0)
                    or np.any(points[:, 0] >= self.width)
                    or np.any(points[:, 1] >= self.height)
                ):
                    raise ValueError("Annotation extends outside the oriented image")
        return self


class EvaluationCorpus(BaseModel):
    model_config = ConfigDict(extra="forbid")
    version: Literal[1] = 1
    policy: Policy
    pages: list[EvaluationPage]

    @model_validator(mode="after")
    def disjoint_patients(self):
        groups, ids = {}, set()
        for page in self.pages:
            if page.id in ids:
                raise ValueError("Duplicate page ID")
            ids.add(page.id)
            if page.patient_group in groups and groups[page.patient_group] != page.split:
                raise ValueError("Patient appears in multiple partitions")
            groups[page.patient_group] = page.split
            if page.split != "development" and page.previously_used_for_development:
                raise ValueError("Development-exposed pages cannot be held-out data")
        return self


def policy_action(annotation, policy: Policy):
    if annotation.action == "ignore":
        return "ignore"
    if annotation.kind in {"DATE", "DATE_TIME"} and annotation.role != "provider":
        return "preserve" if policy == "application-preserve-dates" else "mask"
    return annotation.action


def raster(size, polygons):
    mask = Image.new("1", size)
    draw = ImageDraw.Draw(mask)
    for polygon in polygons:
        draw.polygon([tuple(p) for p in polygon], fill=1)
    return np.asarray(mask, dtype=bool)


def edit_distance(reference, actual):
    previous = list(range(len(actual) + 1))
    for i, expected in enumerate(reference, 1):
        row = [i]
        for j, received in enumerate(actual, 1):
            row.append(min(row[-1] + 1, previous[j] + 1, previous[j - 1] + (expected != received)))
        previous = row
    return previous[-1]


def reading_metrics(reference_lines, actual_lines, minimum_iou=0.5):
    """One-to-one geometric matches; unmatched reference text counts as deletions."""
    if reference_lines is None:
        return {"available": False}
    pairs = sorted(
        (
            (polygon_iou(r.polygon, a.polygon), i, j)
            for i, r in enumerate(reference_lines)
            for j, a in enumerate(actual_lines)
        ),
        reverse=True,
    )
    matches, used = {}, set()
    for overlap, i, j in pairs:
        if overlap >= minimum_iou and i not in matches and j not in used:
            matches[i] = j
            used.add(j)
    chars = words = char_errors = word_errors = exact = annotated = 0
    for i, reference in enumerate(reference_lines):
        if reference.text is None:
            continue
        actual = actual_lines[matches[i]].text if i in matches else ""
        chars += len(reference.text)
        words += len(reference.text.split())
        char_errors += edit_distance(reference.text, actual)
        word_errors += edit_distance(reference.text.split(), actual.split())
        exact += actual == reference.text
        annotated += 1
    return {
        "available": True,
        "minimum_iou": minimum_iou,
        "reference_lines": len(reference_lines),
        "matched_lines": len(matches),
        "unmatched_predictions": len(actual_lines) - len(used),
        "transcribed_reference_lines": annotated,
        "exact_lines": exact,
        "reference_characters": chars,
        "character_errors": char_errors,
        "reference_words": words,
        "word_errors": word_errors,
        "cer_on_reference_lines": char_errors / chars if chars else None,
        "wer_on_reference_lines": word_errors / words if words else None,
    }


def measure_page(
    page, source, output, policy: Policy, *, completed=True, ink_threshold=170, mask_bitmap=None
):
    if source.size != (page.width, page.height) or source.size != output.size:
        raise ValueError("Image and annotation dimensions disagree")
    truth, actual = np.asarray(source.convert("RGB")), np.asarray(output.convert("RGB"))
    ink = truth.mean(axis=2) < ink_threshold
    opaque = np.all(actual == 0, axis=2)
    # Original black letters are not evidence that they were covered by a mask.
    if mask_bitmap is not None:
        if mask_bitmap.size != source.size:
            raise ValueError("Mask bitmap dimensions disagree")
        opaque &= np.asarray(mask_bitmap.convert("L")) == 255
    else:
        opaque &= np.any(truth != 0, axis=2)
    changed = np.any(truth != actual, axis=2)
    groups = {
        action: [a.polygon for a in page.annotations if policy_action(a, policy) == action]
        for action in ("mask", "preserve", "ignore")
    }
    ignore = raster(source.size, groups["ignore"])
    sensitive = raster(source.size, groups["mask"]) & ink & ~ignore
    preserved = raster(source.size, groups["preserve"]) & ink & ~ignore
    fields = []
    for annotation in page.annotations:
        if policy_action(annotation, policy) != "mask":
            continue
        region = raster(source.size, [annotation.polygon]) & ink & ~ignore
        count = int(region.sum())
        covered = int((region & opaque).sum()) if completed else 0
        fields.append(
            {
                "id": annotation.id,
                "kind": annotation.kind,
                "role": annotation.role,
                "ink_pixels": count,
                "covered_pixels": covered,
                "complete": completed and count > 0 and count == covered,
            }
        )
    leak = int((sensitive & ~opaque).sum()) if completed else int(sensitive.sum())
    return {
        "completed": completed,
        "evaluated_fields": sum(f["ink_pixels"] > 0 for f in fields),
        "empty_fields": sum(f["ink_pixels"] == 0 for f in fields),
        "incomplete_fields": sum(not f["complete"] for f in fields if f["ink_pixels"] > 0),
        "fields": fields,
        "sensitive_ink_pixels": int(sensitive.sum()),
        "leaked_ink_pixels": leak,
        "preservation_ink_pixels": int(preserved.sum()),
        "changed_preservation_ink_pixels": int((preserved & changed).sum()) if completed else None,
        "overlap_ink_pixels": int((sensitive & preserved).sum()),
        "ignored_pixels": int(ignore.sum()),
        "ink_threshold": ink_threshold,
    }
