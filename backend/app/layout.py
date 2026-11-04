"""Associate patient fields with printed labels using detected page geometry.

This is a deterministic form-layout pass, not a trained layout classifier. It
keeps evidence of a sensitive field even when neither reader can spell its value.
"""

import re
from dataclasses import dataclass

from .context import form_name_spans, provider_spans, rows_for
from .phi import (
    ALL_LABELS,
    CLINICAL_CLAUSE,
    CLINICAL_HEADING,
    DATES,
    FIELD,
    GEO_LABEL,
    ID_LABEL,
    NAME_LABEL,
    PHONE_LABEL,
    SSN_LABEL,
    PhiDetector,
    is_state_or_country,
    merge_entities,
    name_value_end,
)
from .schemas import Entity, Line, Polygon

PURE_LABEL = re.compile(
    rf"(?i)^(?P<label>(?:patient(?:'s)?[ \t]+)?(?:{ALL_LABELS})|"
    r"patient|mr\.?\s*/\s*mrs\.?)[:= ._-]*$"
)


@dataclass
class FieldArea:
    kind: str
    polygon: Polygon
    line_index: int | None
    start: int = 0  # Global character offsets; empty for unrecognized/undetected ink.
    end: int = 0
    inferred: bool = False
    distance: float = 0.0


def bounds(polygon):
    return (
        min(p[0] for p in polygon),
        min(p[1] for p in polygon),
        max(p[0] for p in polygon),
        max(p[1] for p in polygon),
    )


def rectangle(x0, y0, x1, y1):
    return [[x0, y0], [x1, y0], [x1, y1], [x0, y1]]


def field_kind(label):
    for value in (label.strip(), re.sub(r"(?i)^patient(?:'s)?[ \t]+", "", label.strip())):
        for kind, pattern in (
            ("NAME", rf"{NAME_LABEL}|patient|mr\.?\s*/\s*mrs\.?"),
            ("GEOGRAPHIC", GEO_LABEL),
            ("PHONE", PHONE_LABEL),
            ("SSN", SSN_LABEL),
            ("IDENTIFIER", ID_LABEL),
        ):
            if re.fullmatch(pattern, value, re.I):
                return kind
    return None


def span_polygon(line, start, end):
    """A crop must cover complete, exactly aligned words, or the complete line."""
    if start == 0 and end == len(line.text):
        return line.polygon
    words = [w for w in line.words if w.start < end and w.end > start]
    if not words or any(w.start < start or w.end > end for w in words):
        return None
    covered = {i for w in words for i in range(w.start, w.end)}
    if any(i not in covered for i in range(start, end) if not line.text[i].isspace()):
        return None
    points = [point for word in words for point in word.polygon]
    return rectangle(*bounds(points))


def locate_fields(text: str, lines: list[Line], size: tuple[int, int]) -> list[FieldArea]:
    """Find inline, right-of-label, and directly-below-label patient values.

    Dates, clinical headings, other labels, provider blocks, and column gaps
    stop association. A label without a detected value gets a bounded right-hand
    field band, so undetected handwriting on that row can still be covered.
    """
    rows = rows_for(text, lines)
    providers = provider_spans(rows, form_name_spans(rows))
    pure = {i: PURE_LABEL.fullmatch(line.text.strip()) for i, line in enumerate(lines)}
    areas = []

    def protected(line):
        return any(a < line.end and b > line.start for a, b in providers)

    def barrier(index):
        line = lines[index]
        return bool(
            pure[index]
            or FIELD.search(line.text)
            or protected(line)
            or CLINICAL_HEADING.search(line.text)
            or CLINICAL_CLAUSE.search(line.text)
            or any(pattern.search(line.text) for pattern in DATES)
            or re.search(
                r"(?i)^\s*(?:age|sex|gender|dob|date|bp|rx|plan|rest|take|follow-up)\b", line.text
            )
        )

    for index, anchor in enumerate(lines):
        if protected(anchor):
            continue
        matches = list(FIELD.finditer(anchor.text))
        # Inline values are associated by text offsets; never split a crop by
        # estimated character widths when the recognizer did not align words.
        for n, match in enumerate(matches):
            kind = field_kind(match.group("label"))
            if kind is None:
                continue
            start = match.end()
            end = matches[n + 1].start() if n + 1 < len(matches) else len(anchor.text)
            delimiter = re.search(r"[;|]", anchor.text[start:end])
            if delimiter:
                end = start + delimiter.start()
            end = name_value_end(anchor.text, start, end)
            while end > start and anchor.text[end - 1].isspace():
                end -= 1
            while start < end and anchor.text[start].isspace():
                start += 1
            if start >= end:
                continue
            polygon = span_polygon(anchor, start, end)
            # Keep the text association even without a safe partial crop; the
            # redactor will use its existing conservative line fallback.
            areas.append(
                FieldArea(kind, polygon or [], index, anchor.start + start, anchor.start + end)
            )

        match = pure[index]
        if not match or not (kind := field_kind(match.group("label"))):
            continue
        x0, y0, x1, y1 = bounds(anchor.polygon)
        height = y1 - y0
        right_limit = min(size[0] - 1, x1 + max(height * 8, size[0] * 0.45))
        same_row = []
        for other, candidate in enumerate(lines):
            if other == index:
                continue
            a, b, c, d = bounds(candidate.polygon)
            overlap = min(y1, d) - max(y0, b)
            if a >= x1 - 3 and overlap > 0.35 * min(height, d - b):
                same_row.append((a, other))
                if barrier(other):
                    right_limit = min(right_limit, a - 3)
        selected = [i for x, i in sorted(same_row) if x < right_limit and not barrier(i)]
        if not selected:
            below = []
            for other, candidate in enumerate(lines):
                if other == index:
                    continue
                a, b, c, d = bounds(candidate.polygon)
                # A label above its value: short vertical gap, same column.
                if 0 <= b - y1 <= height * 1.5 and abs(a - x0) <= height * 1.5:
                    below.append((b, a, other))
            if below:
                first = min(below)
                if not barrier(first[2]):
                    selected = [first[2]]

        if kind == "GEOGRAPHIC" and selected:
            # Postal addresses often continue below their first value. Follow
            # only close rows in that value's column, stopping at any new field
            # or clinical cue rather than extending a whole demographic block.
            previous = max(selected, key=lambda i: bounds(lines[i].polygon)[3])
            for _ in range(2):
                a, b, c, d = bounds(lines[previous].polygon)
                nearby = []
                for other, candidate in enumerate(lines):
                    if other == index or other in selected:
                        continue
                    left, top, _, _ = bounds(candidate.polygon)
                    if 0 <= top - d <= height * 1.5 and abs(left - a) <= height * 1.5:
                        nearby.append((top, left, other))
                if not nearby or barrier(min(nearby)[2]):
                    break
                previous = min(nearby)[2]
                selected.append(previous)

        for other in selected:
            candidate = lines[other]
            if kind == "GEOGRAPHIC" and is_state_or_country(candidate.text.strip(" ,")):
                continue
            a, b, _, _ = bounds(candidate.polygon)
            distance = max(0, a - x1) / height + 2 * max(0, b - y1) / height
            areas.append(
                FieldArea(
                    kind,
                    candidate.polygon,
                    other,
                    candidate.start,
                    candidate.end,
                    distance=distance,
                )
            )

        if not selected:
            # Bound undetected ink to this row and stop at the next printed
            # field/column. Never infer a free-form block elsewhere on the page.
            left = x1 + 2
            top, bottom = max(0, y0 - height * 0.12), min(size[1] - 1, y1 + height * 0.12)
            if right_limit > left + height:
                areas.append(
                    FieldArea(kind, rectangle(left, top, right_limit, bottom), None, inferred=True)
                )

    # A box can sit below one label and to the right of another. Keep the
    # nearest field association instead of assigning two conflicting categories.
    unique = {}
    for area in areas:
        key = (area.line_index, area.start, area.end, tuple(map(tuple, area.polygon)))
        if key not in unique or area.distance < unique[key].distance:
            unique[key] = area
    return list(unique.values())


def field_entities(text: str, fields: list[FieldArea]) -> list[Entity]:
    entities = []
    dates = [match.span() for pattern in DATES for match in pattern.finditer(text)]

    def add(kind, start, end, source="layout-field"):
        parts = [(start, end)]
        for a, b in dates:
            parts = [
                piece
                for left, right in parts
                for piece in ((left, min(right, a)), (max(left, b), right))
                if piece[0] < piece[1]
            ]
        for left, right in parts:
            while left < right and text[left].isspace():
                left += 1
            while right > left and text[right - 1].isspace():
                right -= 1
            if left < right and text[left:right].strip():
                entities.append(
                    Entity(
                        kind=kind,
                        text=text[left:right],
                        start=left,
                        end=right,
                        source="layout-field",
                    )
                )

    for area in fields:
        if area.start >= area.end:
            continue
        if area.kind == "GEOGRAPHIC":
            PhiDetector._add_geography(text, area.start, area.end, add)
        else:
            add(area.kind, area.start, area.end)
    return merge_entities(entities, text)
