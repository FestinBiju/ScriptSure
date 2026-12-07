"""Geometry support cannot create PHI decisions or veto visually supported candidates."""

import re
from dataclasses import replace

import cv2
import numpy as np
from PIL import ImageDraw

from ..geometry import polygon_iou
from .views import bounds, context_view, pixel_box, rectangle


def complete_edge_strokes(image, polygon, max_padding=6):
    """Finish clipped strokes near an already-verified value box, not find words.

    Only ink connected to the supported box can extend it. If strokes continue
    beyond the small search margin, or expansion catches unrelated ink, abstain.
    """
    x0, y0, x1, y1 = pixel_box(polygon, image.size)
    left, top = max(0, x0 - max_padding), max(0, y0 - max_padding)
    right, bottom = min(image.width, x1 + max_padding + 1), min(image.height, y1 + max_padding + 1)
    crop = np.asarray(image.crop((left, top, right, bottom)).convert("L"))
    count, labels, stats, _ = cv2.connectedComponentsWithStats((crop < 190).astype("uint8"), 8)
    anchors = set(np.unique(labels[y0 - top : y1 - top + 1, x0 - left : x1 - left + 1])) - {0}
    if not anchors:
        return None
    a, b, c, d = x0 - left, y0 - top, x1 - left, y1 - top
    for label in range(1, count):
        if label not in anchors:
            continue
        x, y, width, height, _ = stats[label]
        if (
            (x == 0 and left > 0)
            or (y == 0 and top > 0)
            or (x + width == crop.shape[1] and right < image.width)
            or (y + height == crop.shape[0] and bottom < image.height)
        ):
            return None
        a, b, c, d = min(a, x), min(b, y), max(c, x + width - 1), max(d, y + height - 1)
    a, b = max(0, a - 1), max(0, b - 1)
    c, d = min(crop.shape[1] - 1, c + 1), min(crop.shape[0] - 1, d + 1)
    if set(np.unique(labels[b : d + 1, a : c + 1])) - anchors - {0}:
        return None
    return rectangle([int(a + left), int(b + top), int(c + left), int(d + top)])


def ocr_polygons(proposal, lines, image_size):
    text = proposal.candidate.text.strip()
    if not text:
        return []
    matches = []
    for line in lines:
        for match in re.finditer(re.escape(text), line.text, flags=re.IGNORECASE):
            start, end = match.span()
            if (start and line.text[start - 1].isalnum()) or (
                end < len(line.text) and line.text[end].isalnum()
            ):
                continue
            words = [w for w in line.words if w.start < end and w.end > start]
            covered = {i for w in words for i in range(max(start, w.start), min(end, w.end))}
            required = {i for i in range(start, end) if not line.text[i].isspace()}
            if not words or not required <= covered:
                continue
            # A word box containing additional clinical text is not precise alignment.
            if any(w.start < start or w.end > end for w in words):
                continue
            polygons = [w.polygon for w in words]
            extent = rectangle(bounds([point for p in polygons for point in p]))
            try:
                overlap = polygon_iou(extent, proposal.polygon)
            except ValueError:
                continue
            if overlap >= 0.2:
                matches.append((overlap, polygons))
    if not matches:
        return []
    matches.sort(key=lambda item: item[0], reverse=True)
    if len(matches) > 1 and matches[1][0] >= matches[0][0] * 0.8:
        return []  # Repeated identical values must retain occurrence identity.
    result = []
    for polygon in matches[0][1]:
        x0, y0, x1, y1 = pixel_box(polygon, image_size)
        result.append(
            rectangle(
                [
                    max(0, x0 - 2),
                    max(0, y0 - 1),
                    min(image_size[0] - 1, x1 + 2),
                    min(image_size[1] - 1, y1 + 1),
                ]
            )
        )
    return result


def localized_ocr(image, proposal, ocr):
    view = context_view(image, proposal.polygon, proposal.id + "-ocr")
    lines = ocr.extract(view.image)
    mapped = []
    for line in lines:
        mapped.append(
            replace(
                line,
                polygon=view.to_source.map(line.polygon),
                words=[
                    replace(word, polygon=view.to_source.map(word.polygon)) for word in line.words
                ],
            )
        )
    return mapped


def source_ink(image, polygons):
    if not polygons:
        return 0
    x0, y0, x1, y1 = pixel_box([point for p in polygons for point in p], image.size)
    crop = image.crop((x0, y0, x1 + 1, y1 + 1)).convert("L")
    mask = crop.copy()
    mask.paste(0, (0, 0, *mask.size))
    draw = ImageDraw.Draw(mask)
    for polygon in polygons:
        draw.polygon([(x - x0, y - y0) for x, y in polygon], fill=255)
    return int(((np.asarray(crop) < 190) & (np.asarray(mask) > 0)).sum())


def preservation_conflict(image, polygons, protected):
    """Do not conceal conflicting visible text by merely trimming a proposed box."""
    for polygon in polygons:
        x0, y0, x1, y1 = bounds(polygon)
        for other in protected:
            a, b, c, d = bounds(other)
            intersection = (max(x0, a), max(y0, b), min(x1, c), min(y1, d))
            if intersection[2] > intersection[0] and intersection[3] > intersection[1]:
                if source_ink(image, [rectangle(intersection)]) >= 4:
                    return True
    return False
