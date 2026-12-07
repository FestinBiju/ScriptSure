"""Recover separated ink lines and join nearby fragments without invented word boxes."""

from dataclasses import dataclass, replace

import cv2
import numpy as np

from .detection import source_box
from .geometry import rectify
from .layout import PURE_LABEL, bounds, rectangle
from .phi import CLINICAL_HEADING, FIELD
from .schemas import Line, ReviewRegion, Word


@dataclass
class LineHypothesis:
    id: str
    parents: tuple[str, ...]
    polygon: list[list[float]]
    reason: str


def split_lines(image, polygon):
    crop, transform = rectify(image, polygon, padding=2)
    gray = np.asarray(crop.convert("L"))
    ink = ((gray < 180) * 255).astype(np.uint8)
    rules = cv2.morphologyEx(ink, cv2.MORPH_OPEN, np.ones((1, max(50, crop.width // 2)), np.uint8))
    ink[rules > 0] = 0
    count, _, stats, _ = cv2.connectedComponentsWithStats(ink)
    heights = [stats[i, 3] for i in range(1, count) if stats[i, 4] >= 8 and stats[i, 3] >= 4]
    if not heights:
        return []
    typical = float(np.median(heights))
    active = (ink > 0).sum(axis=1) >= max(2, crop.width * 0.003)
    occupied = np.flatnonzero(active)
    if not len(occupied):
        return []
    cuts = np.flatnonzero(np.diff(occupied) > max(3, typical * 0.3)) + 1
    bands = [list(group) for group in np.split(occupied, cuts)]
    # A dot or accent separated from its body is not another writing line.
    for index in range(len(bands) - 1, -1, -1):
        if len(bands) > 1 and bands[index][-1] - bands[index][0] < max(4, typical * 0.4):
            nearest = min(
                (j for j in range(len(bands)) if j != index),
                key=lambda j: abs(np.mean(bands[j]) - np.mean(bands[index])),
            )
            bands[nearest] = sorted(bands[nearest] + bands[index])
            bands.pop(index)
    if not 2 <= len(bands) <= 8 or crop.height < typical * 1.8:
        return []
    inverse = transform.inverse()
    polygons = []
    for index, band in enumerate(bands):
        upper = 0 if index == 0 else (bands[index - 1][-1] + band[0]) / 2
        lower = crop.height - 1 if index == len(bands) - 1 else (band[-1] + bands[index + 1][0]) / 2
        polygons.append(
            inverse.map(rectangle(2, max(2, upper), crop.width - 3, min(crop.height - 3, lower)))
        )
    return polygons


def join_fragments(lines):
    """Preserve each fragment's own geometry when forming a logical line."""
    ordered = sorted(lines, key=lambda row: (bounds(row.polygon)[1], bounds(row.polygon)[0]))
    used, result = set(), []
    for i, first in enumerate(ordered):
        if i in used:
            continue
        group = [first]
        used.add(i)
        if not (
            PURE_LABEL.fullmatch(first.text.strip())
            or FIELD.search(first.text)
            or CLINICAL_HEADING.search(first.text)
        ):
            previous = first
            for j, other in enumerate(ordered):
                if (
                    j in used
                    or PURE_LABEL.fullmatch(other.text.strip())
                    or FIELD.search(other.text)
                ):
                    continue
                x0, y0, x1, y1 = bounds(previous.polygon)
                a, b, c, d = bounds(other.polygon)
                height = min(y1 - y0, d - b)
                if (
                    0 <= a - x1 <= height * 1.1
                    and abs((b + d - y0 - y1) / 2) <= height * 0.35
                    and max(y1 - y0, d - b) <= height * 1.7
                ):
                    group.append(other)
                    used.add(j)
                    previous = other
        if len(group) == 1:
            result.append(first)
            continue
        value, words = "", []
        for row in group:
            offset = len(value)
            value += row.text + " "
            if row.words:
                words.extend(
                    replace(word, start=word.start + offset, end=word.end + offset)
                    for word in row.words
                )
            elif row.text:
                words.append(
                    Word(row.text, offset, offset + len(row.text), row.polygon, row.confidence)
                )
        points = [point for row in group for point in row.polygon]
        result.append(
            Line(
                value.rstrip(),
                min(row.confidence for row in group),
                rectangle(*bounds(points)),
                words=words,
                region_id=first.region_id + "-joined",
                provenance="joined",
            )
        )
    return result


def reconstruct_page(image, evidence, ocr, maximum):
    result, hypotheses = [], []
    for row in evidence.lines:
        try:
            parts = split_lines(image, row.polygon)
        except ValueError:
            result.append(row)
            evidence.review.append(
                ReviewRegion(
                    region_id=row.region_id,
                    box=source_box(row.polygon, image.size),
                    stage="segmentation",
                    reason="This region's boundaries could not be used to separate writing lines.",
                )
            )
            continue
        if not parts:
            result.append(row)
            continue
        if len(result) + len(parts) > maximum:
            result.append(row)
            evidence.coverage.budget_exhausted = True
            evidence.review.append(
                ReviewRegion(
                    region_id=row.region_id,
                    box=source_box(row.polygon, image.size),
                    stage="segmentation",
                    reason="This writing may contain several unresolved lines.",
                )
            )
            continue
        try:
            readings = ocr.recognize_regions(image, parts)
            if len(readings) != len(parts):
                raise ValueError("Incomplete split reading")
        except Exception:
            readings = [Line("", 0.0, polygon) for polygon in parts]
        for index, reading in enumerate(readings):
            region_id = f"{row.region_id}-line-{index}"
            hypotheses.append(
                LineHypothesis(
                    region_id, (row.region_id,), reading.polygon, "Separated local ink bands"
                )
            )
            result.append(replace(reading, region_id=region_id, provenance="split"))
    evidence.lines = join_fragments(result)
    return hypotheses
