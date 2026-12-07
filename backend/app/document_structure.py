"""Occurrence-level field continuation supported by geometry and existing NER."""

import re
from dataclasses import dataclass

import cv2
import numpy as np

from .context import NAME_ANCHOR, form_name_spans, provider_spans, rows_for
from .detection import same_line_coverage, source_box
from .geometry import polygon_iou
from .layout import PURE_LABEL, FieldArea, bounds
from .phi import (
    CLINICAL_CLAUSE,
    CLINICAL_HEADING,
    DATES,
    FIELD,
    PERSON_CONTEXT,
    STREET,
    is_state_or_country,
)
from .schemas import Entity, ReviewRegion


@dataclass
class FieldRelation:
    source_id: str
    target_id: str
    kind: str
    relation: str
    evidence: tuple[str, ...]


def carry_sensitive_text(original_lines, original_entities, revised_lines):
    """Keep known sensitivity when geometry is reorganized and text offsets change."""

    def overlaps(first, second):
        try:
            return polygon_iou(first, second) > 0.1 or same_line_coverage(first, second)
        except ValueError:
            return False

    carried = []
    for entity in original_entities:
        for original_index, original in enumerate(original_lines):
            start, end = max(entity.start, original.start), min(entity.end, original.end)
            if start >= end:
                continue
            value = original.text[start - original.start : end - original.start]
            words = [
                word
                for word in original.words
                if word.start < end - original.start and word.end > start - original.start
            ]
            polygons = [word.polygon for word in words] or [original.polygon]
            for row in revised_lines:
                original_id = original.region_id or f"page-{original_index}"
                if row.provenance == "page" and row.region_id and row.region_id != original_id:
                    continue
                same_region = row.region_id == original_id and row.provenance == "page"
                if not row.text or (
                    not same_region
                    and not any(overlaps(row.polygon, polygon) for polygon in polygons)
                ):
                    continue
                match = row.text.casefold().find(value.casefold())
                if match >= 0:
                    parts = [(match, match + len(value))]
                else:
                    # Overlapping lines are not interchangeable. Map sensitivity to
                    # aligned words or crops substantially contained in its source.
                    def contained(candidate):
                        points = np.asarray(candidate, dtype=np.float32)
                        area = abs(cv2.contourArea(points))
                        return area > 0 and any(
                            cv2.intersectConvexConvex(points, np.asarray(p, dtype=np.float32))[0]
                            / area
                            >= 0.85
                            for p in polygons
                        )

                    parts = [
                        (word.start, word.end) for word in row.words if contained(word.polygon)
                    ]
                    if not parts and contained(row.polygon):
                        parts = [(0, len(row.text))]
                for pattern in DATES:
                    for date in pattern.finditer(row.text):
                        parts = [
                            piece
                            for left, right in parts
                            for piece in (
                                (left, min(right, date.start())),
                                (max(left, date.end()), right),
                            )
                            if piece[0] < piece[1]
                        ]
                for left, right in parts:
                    if row.text[left:right].strip():
                        carried.append(
                            Entity(
                                kind=entity.kind,
                                text=row.text[left:right],
                                start=row.start + left,
                                end=row.start + right,
                                source="carried-sensitivity",
                            )
                        )
    return carried


def check_name_anchors(entities, lines, size):
    """A weak recovered honorific cannot by itself establish a patient-name field."""
    anchors = [line for line in lines if NAME_ANCHOR.fullmatch(line.text.strip())]
    accepted, reviews = [], []
    for entity in entities:
        value_lines = [row for row in lines if row.start < entity.end and row.end > entity.start]
        if entity.kind == "NAME" and entity.source == "ner":
            supported = any(
                PERSON_CONTEXT.search(row.text[: max(0, entity.start - row.start)])
                for row in value_lines
            )
            if supported:
                accepted.append(entity)
            else:
                for row in value_lines:
                    reviews.append(
                        ReviewRegion(
                            region_id=row.region_id,
                            box=source_box(row.polygon, size),
                            stage="role",
                            reason=(
                                "A possible name has an unclear role; "
                                "verify whether it is patient information."
                            ),
                        )
                    )
            continue
        if entity.source != "patient-form":
            accepted.append(entity)
            continue
        supported = False
        for row in value_lines:
            a, b, c, d = bounds(row.polygon)
            for anchor in anchors:
                x0, y0, x1, y1 = bounds(anchor.polygon)
                if (
                    anchor.confidence >= 0.8
                    and 0 <= a - x1 <= 8 * (y1 - y0)
                    and min(y1, d) - max(y0, b) > 0.35 * min(y1 - y0, d - b)
                ):
                    supported = True
        if supported:
            accepted.append(entity)
        else:
            for row in value_lines:
                reviews.append(
                    ReviewRegion(
                        region_id=row.region_id,
                        box=source_box(row.polygon, size),
                        stage="role",
                        reason="The possible name label is uncertain; verify this field.",
                    )
                )
    return accepted, reviews


def extend_fields(text, lines, fields, detector, size):
    """No whole-block role exemption; each continuation keeps its own polygon."""
    rows = rows_for(text, lines)
    providers = provider_spans(rows, form_name_spans(rows))
    result, relations, review = list(fields), [], []
    assigned = {area.line_index for area in fields if area.line_index is not None}

    def barrier(row):
        return (
            FIELD.search(row.text)
            or PURE_LABEL.fullmatch(row.text.strip())
            or CLINICAL_CLAUSE.search(row.text)
            or CLINICAL_HEADING.search(row.text)
            or any(pattern.search(row.text) for pattern in DATES)
            or any(a < row.end and b > row.start for a, b in providers)
        )

    for area in fields:
        if area.kind not in {"NAME", "GEOGRAPHIC"} or area.line_index is None or not area.polygon:
            continue
        previous = lines[area.line_index]
        value = text[area.start : area.end].strip()
        polygon = area.polygon
        for _ in range(1 if area.kind == "NAME" else 2):
            x0, y0, x1, y1 = bounds(polygon)
            height = max(1, y1 - y0)
            candidates = []
            for index, candidate in enumerate(lines):
                if index in assigned or candidate is previous:
                    continue
                a, b, c, d = bounds(candidate.polygon)
                overlap = min(x1, c) - max(x0, a)
                if (
                    0 <= b - y1 <= height * 1.4
                    and overlap > 0.35 * min(x1 - x0, c - a)
                    and abs(a - x0) <= height * 3
                ):
                    candidates.append((b - y1, abs(a - x0), index))
            if not candidates:
                break
            _, _, index = min(candidates)
            candidate = lines[index]
            if barrier(candidate) or is_state_or_country(candidate.text.strip()):
                break
            combined = value + " " + candidate.text.strip()
            supported = False
            if area.kind == "NAME" and re.fullmatch(r"[A-Za-z .’'-]+", combined):
                if len(combined.split()) <= 5:
                    doc = detector.nlp(combined)
                    supported = any(
                        ent.label_ == "PERSON"
                        and ent.start_char == 0
                        and ent.end_char == len(combined)
                        for ent in doc.ents
                    )
            elif area.kind == "GEOGRAPHIC":
                doc = detector.nlp(candidate.text)
                supported = bool(
                    STREET.search(candidate.text)
                    or re.fullmatch(
                        r"(?i)(?:apt\.?|apartment|flat|unit|pin|zip)\s*[#:]?\s*[A-Z0-9 -]+",
                        candidate.text.strip(),
                    )
                    or any(ent.label_ in {"GPE", "LOC", "FAC"} for ent in doc.ents)
                )
            target_id = candidate.region_id or f"line-{index}"
            relations.append(
                FieldRelation(
                    previous.region_id,
                    target_id,
                    area.kind,
                    "continuation",
                    (
                        "same column",
                        "short vertical gap",
                        "NER/format support" if supported else "meaning unresolved",
                    ),
                )
            )
            if not supported:
                review.append(
                    ReviewRegion(
                        region_id=target_id,
                        box=source_box(candidate.polygon, size),
                        stage="role",
                        reason="This may continue a patient field; verify its role.",
                    )
                )
                break
            result.append(
                FieldArea(area.kind, candidate.polygon, index, candidate.start, candidate.end)
            )
            assigned.add(index)
            candidate.block_id = previous.block_id or previous.region_id
            previous, polygon, value = candidate, candidate.polygon, combined
    return result, relations, review
