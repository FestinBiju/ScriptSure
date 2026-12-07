"""Bounded full-page detection recovery with source-coordinate provenance."""

import time
from dataclasses import dataclass, field, replace

import cv2
import numpy as np
from PIL import ImageDraw

from .geometry import Transform, polygon_iou, validated_polygon
from .layout import bounds, rectangle
from .schemas import CoverageSummary, Line, ReviewRegion


@dataclass
class PageEvidence:
    lines: list[Line]
    baseline: list[Line]
    review: list[ReviewRegion] = field(default_factory=list)
    coverage: CoverageSummary = field(default_factory=CoverageSummary)
    provenance: dict[str, list[str]] = field(default_factory=dict)


def tile_boxes(size, side, overlap):
    def positions(length):
        if length <= side:
            return [0]
        starts = list(range(0, length - side + 1, side - overlap))
        if starts[-1] != length - side:
            starts.append(length - side)
        return starts

    w, h = size
    if w <= side and h <= side:
        return []
    return [(x, y, min(w, x + side), min(h, y + side)) for y in positions(h) for x in positions(w)]


def source_box(polygon, size):
    x0, y0, x1, y1 = bounds(polygon)
    return [
        max(0, int(np.floor(x0))),
        max(0, int(np.floor(y0))),
        min(size[0] - 1, int(np.ceil(x1))),
        min(size[1] - 1, int(np.ceil(y1))),
    ]


def same_line_coverage(first, second):
    """A tile fragment of an existing line is supporting geometry, not a new row."""
    try:
        overlap = polygon_iou(first, second)
    except ValueError:
        return False
    if overlap >= 0.55:
        return True
    a, b = np.asarray(first, dtype=np.float32), np.asarray(second, dtype=np.float32)
    intersection, _ = cv2.intersectConvexConvex(a, b)
    small = min(abs(cv2.contourArea(a)), abs(cv2.contourArea(b)))
    ah = max(np.linalg.norm(a[3] - a[0]), np.linalg.norm(a[2] - a[1]))
    bh = max(np.linalg.norm(b[3] - b[0]), np.linalg.norm(b[2] - b[1]))
    va, vb = a[1] - a[0], b[1] - b[0]
    cosine = abs(float(np.dot(va, vb))) / max(1e-6, np.linalg.norm(va) * np.linalg.norm(vb))
    return (
        small > 0
        and intersection / small >= 0.85
        and max(ah, bh) / max(1, min(ah, bh)) < 1.8
        and cosine > 0.98
    )


def uncovered_ink(image, lines, maximum=24):
    """Proposals only: ink can be a stamp, rule, noise, or undetected text."""
    scale = min(1, 1600 / max(image.size))
    size = tuple(max(1, round(value * scale)) for value in image.size)
    small = image.resize(size).convert("L")
    gray = np.asarray(small)
    ink = ((gray < 180) * 255).astype(np.uint8)
    covered = small.copy()
    covered.paste(0, (0, 0, *size))
    draw = ImageDraw.Draw(covered)
    for line in lines:
        draw.polygon([(x * scale, y * scale) for x, y in line.polygon], fill=255)
    coverage = cv2.dilate(np.asarray(covered), np.ones((5, 5), np.uint8))
    remaining = np.where(coverage > 0, 0, ink).astype(np.uint8)
    # Remove long form rules from proposals, never from the OCR/source image.
    rules = cv2.morphologyEx(remaining, cv2.MORPH_OPEN, np.ones((1, 80), np.uint8))
    remaining[rules > 0] = 0
    joined = cv2.dilate(remaining, np.ones((5, 13), np.uint8))
    count, labels, stats, _ = cv2.connectedComponentsWithStats(joined)
    candidates = []
    for index in range(1, count):
        x, y, w, h, _ = stats[index]
        if stats[index, 4] < 35:
            continue
        pixels = int(
            np.count_nonzero(remaining[y : y + h, x : x + w][labels[y : y + h, x : x + w] == index])
        )
        if pixels < 35 or w < 8 or h < 5 or w / max(h, 1) > 40:
            continue
        polygon = rectangle(
            max(0, (x - 4) / scale),
            max(0, (y - 4) / scale),
            min(image.width - 1, (x + w + 4) / scale),
            min(image.height - 1, (y + h + 4) / scale),
        )
        candidates.append((pixels, polygon))
    candidates.sort(key=lambda candidate: candidate[0], reverse=True)
    return [polygon for _, polygon in candidates[:maximum]], len(candidates) > maximum


def recover_page(image, baseline, ocr, settings, fields=()):
    evidence = PageEvidence(
        [replace(row, region_id=f"page-{i}") for i, row in enumerate(baseline)], baseline
    )
    started = time.monotonic()
    pixels_used = 0
    boxes = tile_boxes(image.size, settings.beta_tile_size, settings.beta_tile_overlap)
    evidence.coverage.tiles_planned = len(boxes)
    seen = [line.polygon for line in evidence.lines]
    additions = []

    def budget(area):
        return (
            time.monotonic() - started < settings.beta_max_seconds
            and pixels_used + area <= settings.beta_max_work_pixels
            and len(seen) < settings.beta_max_regions
        )

    def review(polygon, region_id, reason):
        evidence.review.append(
            ReviewRegion(
                region_id=region_id,
                box=source_box(polygon, image.size),
                stage="detection",
                reason=reason,
            )
        )

    def detect(box, origin):
        nonlocal pixels_used
        x0, y0, x1, y1 = box
        crop = image.crop(box)
        pixels_used += crop.width * crop.height
        transform = Transform.translation(x0, y0)
        try:
            detected = ocr.detect_regions(crop)
        except Exception:
            review(rectangle(*box), origin, "Text detection could not check this area.")
            return False
        for local in detected:
            try:
                polygon = transform.map(validated_polygon(local, crop.size))
                validated_polygon(polygon, image.size)
            except ValueError:
                review(rectangle(*box), origin, "A detected region had uncertain boundaries.")
                continue
            if any(same_line_coverage(polygon, other) for other in seen):
                continue
            if len(seen) >= settings.beta_max_regions:
                evidence.coverage.budget_exhausted = True
                review(polygon, origin, "The region limit was reached before this area was read.")
                break
            seen.append(polygon)
            additions.append((polygon, origin))
        return True

    for index, box in enumerate(boxes):
        area = (box[2] - box[0]) * (box[3] - box[1])
        if index >= settings.beta_max_tiles or not budget(area):
            evidence.coverage.budget_exhausted = True
            review(
                rectangle(*box), f"tile-{index}", "This page area exceeded the detection budget."
            )
            continue
        if detect(box, f"tile-{index}"):
            evidence.coverage.tiles_processed += 1
        else:
            evidence.coverage.tiles_failed += 1

    def recognize_additions():
        if not additions:
            return
        polygons = [polygon for polygon, _ in additions]
        try:
            rows = ocr.recognize_regions(image, polygons)
            if len(rows) != len(polygons):
                raise ValueError("Incomplete recognition")
        except Exception:
            rows = [Line("", 0, polygon) for polygon in polygons]
            for i, polygon in enumerate(polygons):
                review(polygon, f"unreadable-{i}", "Detected writing could not be transcribed.")
        for row, (polygon, origin) in zip(rows, additions, strict=True):
            region_id = f"region-{len(evidence.lines)}"
            evidence.lines.append(replace(row, region_id=region_id, provenance=origin))
            evidence.provenance[region_id] = [origin]
            if not row.text.strip():
                review(
                    polygon,
                    region_id,
                    "Detected writing is unreadable; verify whether it is patient information.",
                )
        additions.clear()

    recognize_additions()
    residual, truncated = uncovered_ink(image, evidence.lines)
    inferred = [area.polygon for area in fields if area.inferred and area.polygon]
    targets = inferred + residual
    retried = []
    for polygon in targets:
        if any(polygon_iou(polygon, previous) > 0.5 for previous in retried):
            continue
        box = source_box(polygon, image.size)
        box[2] += 1
        box[3] += 1
        area = (box[2] - box[0]) * (box[3] - box[1])
        if evidence.coverage.retry_attempts >= settings.beta_max_retries or not budget(area):
            evidence.coverage.budget_exhausted = True
            break
        retried.append(polygon)
        detect(box, f"retry-{evidence.coverage.retry_attempts}")
        evidence.coverage.retry_attempts += 1
    recognize_additions()
    unresolved, more = uncovered_ink(image, evidence.lines)
    for index, polygon in enumerate(unresolved):
        review(
            polygon, f"uncovered-{index}", "Possible writing was not resolved; inspect this area."
        )
    if truncated or more:
        review(
            rectangle(0, 0, image.width - 1, image.height - 1),
            "coverage-overflow",
            "Additional ink areas remain beyond the review-region limit.",
        )
    evidence.coverage.regions_detected = len(evidence.lines)
    evidence.coverage.unresolved_regions = len(evidence.review)
    return evidence
