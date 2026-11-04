"""Preserve neighbouring clinical ink when padded OCR rectangles overlap it."""

import math

import cv2
import numpy as np
from PIL import Image


def _bounds(polygon):
    return (
        min(p[0] for p in polygon),
        min(p[1] for p in polygon),
        max(p[0] for p in polygon),
        max(p[1] for p in polygon),
    )


def preserve_neighbouring_ink(source, mask, box, polygon, target_line, lines, entities):
    """Restore only ink components anchored to a different, non-PHI text line.

    A component crossing the middle of the sensitive word is never restored.
    This handles descenders from the line above a date without relying on a
    certificate template, hardcoded pixel coordinates, or a guessed spelling.
    """
    left, top, right, bottom = _bounds(polygon)
    neighbours = []
    for line in lines:
        if line is target_line or any(e.start < line.end and e.end > line.start for e in entities):
            continue
        a, b, c, d = _bounds(line.polygon)
        if (
            a < box[2]
            and c > box[0]
            and b < box[3]
            and d > box[1]
            and abs((b + d) - (top + bottom)) > min(d - b, bottom - top)
        ):
            neighbours.append(line)
    if not neighbours:
        return

    extents = [_bounds(line.polygon) for line in neighbours] + [tuple(box)]
    x0 = max(0, math.floor(min(item[0] for item in extents)) - 2)
    y0 = max(0, math.floor(min(item[1] for item in extents)) - 2)
    x1 = min(source.width, math.ceil(max(item[2] for item in extents)) + 3)
    y1 = min(source.height, math.ceil(max(item[3] for item in extents)) + 3)
    region = np.asarray(source.crop((x0, y0, x1, y1)).convert("RGB"))
    gray = cv2.cvtColor(region, cv2.COLOR_RGB2GRAY)
    _, labels, _, _ = cv2.connectedComponentsWithStats((gray < 220).astype(np.uint8), 8)

    def core_ids(shape, band):
        a, b, c, d = _bounds(shape)
        # Restrict the vertical core to avoid borrowing a descender from an
        # adjacent line. Do not infer per-character horizontal widths.
        b, d = b + (d - b) * band, d - (d - b) * band
        values = labels[
            max(0, math.ceil(b) - y0) : math.floor(d) - y0 + 1,
            max(0, math.floor(a) - x0) : math.ceil(c) - x0 + 1,
        ]
        return set(np.unique(values)) - {0}

    sensitive_ids = core_ids(polygon, 0.35)
    if not sensitive_ids:
        return  # Ambiguous/empty word: retain the conservative opaque mask.
    restore = np.zeros(labels.shape, dtype=bool)
    clinical_ids = set()
    for neighbour in neighbours:
        candidate_ids = core_ids(neighbour.polygon, 0.20) - sensitive_ids
        if not candidate_ids:
            continue
        clinical_ids.update(candidate_ids)
        clinical = np.isin(labels, list(candidate_ids)).astype(np.uint8)
        clinical = cv2.dilate(clinical, np.ones((3, 3), np.uint8)).astype(bool)
        _, b, _, d = _bounds(neighbour.polygon)
        above = b + d < top + bottom
        # Keep the background attached to the clinical stroke, producing a
        # small notch instead of copying a coloured glyph onto a black block.
        for x in range(max(0, box[0] - x0), min(labels.shape[1], box[2] - x0 + 1)):
            ys = np.flatnonzero(clinical[:, x])
            if ys.size:
                if above:
                    restore[: ys.max() + 1, x] = True
                else:
                    restore[ys.min() :, x] = True
    in_box = np.zeros(labels.shape, dtype=bool)
    in_box[box[1] - y0 : box[3] - y0 + 1, box[0] - x0 : box[2] - x0 + 1] = True
    # Detached marks (dots, accents, faint strokes) that are not anchored to a
    # clinical line remain masked too; only established clinical ink is exempt.
    other_ink = ((labels != 0) & ~np.isin(labels, list(clinical_ids))).astype(np.uint8)
    sensitive_guard = cv2.dilate(other_ink, np.ones((5, 5), np.uint8)).astype(bool)
    known_clinical_ink = np.isin(labels, list(clinical_ids))
    restore &= in_box & (~sensitive_guard | known_clinical_ink)
    if restore.any():
        local_restore = restore[box[1] - y0 : box[3] - y0 + 1, box[0] - x0 : box[2] - x0 + 1]
        pixels = np.array(mask)
        pixels[local_restore] = 0
        mask.paste(Image.fromarray(pixels))
