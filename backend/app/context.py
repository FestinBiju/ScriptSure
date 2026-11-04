"""Local form layout and provider-role cues; never infer a name's spelling."""

import re
from dataclasses import dataclass

from .schemas import Line

NAME_ANCHOR = re.compile(
    r"(?i)^(?:patient(?:'s)?(?:[ \t]+name)?|full[ \t]+name|name|"
    r"mr\.?[ \t]*/[ \t]*mrs\.?|m(?:r|rs|s)\.?)[ \t:._=-]*$"
)
PATIENT_CUE = re.compile(
    r"(?i)\b(?:patient(?:'s)?(?:[ \t]+(?:name|address|phone|id))?|"
    r"relative|mother|father|spouse|guardian|employer)[ \t]*[:=]"
)
DEMOGRAPHIC_PREFIX = re.compile(
    r"(?i)^\s*(?:patient(?:'s)?(?:[ \t]+(?:name|address|phone|id))?|"
    r"full[ \t]+name|name|(?:home|residential|mailing)[ \t]+address|address|"
    r"phone|telephone|mobile|relative|mother|father|spouse|guardian|employer)"
    r"[ \t]*[:=]"
)
PROVIDER_MARKER = re.compile(
    r"(?i)\b(?:dr\.|dr(?=[ \t(])|"
    r"(?:doctor|physician|provider|consultant|clinician|surgeon|"
    r"referred[ \t]+by|prescribed[ \t]+by|signed[ \t]+by)"
    r"(?:'s)?(?:[ \t]+(?:name|address|phone|telephone|contact|signature|stamp))?[ \t]*[:=])"
)
CLINIC_HEADER = re.compile(
    r"(?i)\b(?:clinic|hospital|medical[ \t]+(?:centre|center)|"
    r"diagnostic[ \t]+(?:centre|center)|pathlab)\b"
)
NARRATIVE = re.compile(
    r"(?i)\b(?:patient|admitted|treated|discharged|diagnosis|symptoms?|"
    r"medications?|reports?|takes?|born|lives?|works?)\b"
)
PROVIDER_DETAIL = re.compile(
    r"(?i)\b(?:b\.?a\.?m\.?s|m\.?b\.?b\.?s|reg(?:istration)?|licen[cs]e|"
    r"consultant|physician|surgeon|clinic|hospital|room[ \t]+no|suite|floor|"
    r"colony|street|road|avenue|lane|boulevard|phone|telephone|mobile|mob|tel|fax|"
    r"contact|timings?|hours|address|signature)\b"
)
PATIENT_BOUNDARY = re.compile(
    r"(?i)^\s*(?:patient|name|mr\.?\s*/\s*mrs|dob|date|birth|age|sex|gender|"
    r"relative|employer|diagnosis|assessment|medications?|symptoms?|treatment|"
    r"bp|weight|height|ssn|social[ \t]+security)\b"
)


@dataclass
class Row:
    text: str
    start: int
    end: int
    polygon: list[list[float]] | None = None


def rows_for(text: str, lines: list[Line] | None) -> list[Row]:
    if lines is not None:
        return [Row(line.text, line.start, line.end, line.polygon) for line in lines]
    rows, offset = [], 0
    for value in text.splitlines(keepends=True):
        value_text = value.rstrip("\r\n")
        rows.append(Row(value_text, offset, offset + len(value_text)))
        offset += len(value)
    return rows


def bounds(row: Row):
    points = row.polygon
    return (
        min(p[0] for p in points),
        min(p[1] for p in points),
        max(p[0] for p in points),
        max(p[1] for p in points),
    )


def form_name_spans(rows: list[Row]) -> list[tuple[int, int]]:
    """Join name boxes to a printed label by position, independent of NER."""
    spans = []
    for anchor in rows:
        if not anchor.polygon or not NAME_ANCHOR.fullmatch(anchor.text.strip()):
            continue
        x0, y0, x1, y1 = bounds(anchor)
        candidates = []
        for candidate in rows:
            if candidate is anchor or not candidate.polygon:
                continue
            a, b, c, d = bounds(candidate)
            overlap = min(y1, d) - max(y0, b)
            if a >= x1 - 3 and overlap > 0.35 * min(y1 - y0, d - b):
                candidates.append((a, candidate))
        for _, candidate in sorted(candidates, key=lambda item: item[0]):
            value = candidate.text.strip()
            if (
                PATIENT_BOUNDARY.search(value)
                or NARRATIVE.search(value)
                or re.search(r"\d|[:=;]", value)
            ):
                break
            if re.search(r"[A-Za-z]", value):
                spans.append((candidate.start, candidate.end))
    return spans


def provider_spans(rows: list[Row], patient_names=()) -> list[tuple[int, int]]:
    """Identify explicit clinician fields and adjacent clinic contact blocks.

    An explicit patient field takes precedence, including a patient who is a
    doctor. Provider propagation stops at patient fields or a layout gap.
    """
    protected = []
    seeds = []
    for index, row in enumerate(rows):
        if any(a < row.end and b > row.start for a, b in patient_names):
            continue
        patient_fields = list(PATIENT_CUE.finditer(row.text))
        demographic = DEMOGRAPHIC_PREFIX.search(row.text)
        for match in PROVIDER_MARKER.finditer(row.text):
            # Dr. inside a patient-name value is a patient honorific, not a role.
            if match.group().lower().startswith("dr") and (
                demographic or any(p.start() < match.start() for p in patient_fields)
            ):
                continue
            next_patient = next(
                (p.start() for p in patient_fields if p.start() > match.start()), len(row.text)
            )
            protected.append((row.start + match.start(), row.start + next_patient))
            if next_patient == len(row.text) and not patient_fields:
                seeds.append(index)
        if CLINIC_HEADER.search(row.text) and not NARRATIVE.search(row.text) and not demographic:
            protected.append((row.start, row.end))
            seeds.append(index)

    for index in seeds:
        previous = rows[index]
        role_only = bool(
            re.fullmatch(
                r"(?i)\s*(?:doctor|physician|provider|consultant)(?:[ \t]+name)?[ \t:]*",
                previous.text,
            )
        )
        for distance, row in enumerate(rows[index + 1 : index + 6], 1):
            if (
                not row.text.strip()
                or PATIENT_BOUNDARY.search(row.text)
                or NARRATIVE.search(row.text)
            ):
                break
            if any(a < row.end and b > row.start for a, b in patient_names):
                break
            if previous.polygon and row.polygon:
                x0, y0, x1, y1 = bounds(previous)
                a, b, c, d = bounds(row)
                if b - y1 > 2.5 * max(y1 - y0, d - b) or min(x1, c) <= max(x0, a):
                    break
            detail = PROVIDER_DETAIL.search(row.text)
            postal = re.search(r"\b\d{5}(?:-\d{4})?\b|\b\d{3}[ \t]?\d{3}\b", row.text)
            name_after_role = (
                role_only and distance == 1 and re.fullmatch(r"[A-Za-z .(),'’-]+", row.text.strip())
            )
            if not (detail or postal or name_after_role):
                break
            protected.append((row.start, row.end))
            previous = row
    return protected
