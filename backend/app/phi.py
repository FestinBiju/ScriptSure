import re
from datetime import date

import phonenumbers

from .context import form_name_spans, provider_spans, rows_for
from .schemas import Entity, Line

# State/country-only locations are intentionally retained. This can be extended
# for a deployment's geography; the application is an English-language MVP.
STATE_NAMES = {
    value.casefold()
    for value in (
        "Alabama|Alaska|Arizona|Arkansas|California|Colorado|Connecticut|Delaware|"
        "Florida|Georgia|Hawaii|Idaho|Illinois|Indiana|Iowa|Kansas|Kentucky|Louisiana|"
        "Maine|Maryland|Massachusetts|Michigan|Minnesota|Mississippi|Missouri|Montana|"
        "Nebraska|Nevada|New Hampshire|New Jersey|New Mexico|New York State|"
        "North Carolina|North Dakota|Ohio|Oklahoma|Oregon|Pennsylvania|Rhode Island|"
        "South Carolina|South Dakota|Tennessee|Texas|Utah|Vermont|Virginia|Washington State|"
        "West Virginia|Wisconsin|Wyoming|Andhra Pradesh|Arunachal Pradesh|Assam|Bihar|"
        "Chhattisgarh|Goa|Gujarat|Haryana|Himachal Pradesh|Jharkhand|Karnataka|Kerala|"
        "Madhya Pradesh|Maharashtra|Manipur|Meghalaya|Mizoram|Nagaland|Odisha|Punjab|"
        "Rajasthan|Sikkim|Tamil Nadu|Telangana|Tripura|Uttar Pradesh|Uttarakhand|West Bengal|"
        "India|USA|US|United States|United States of America|UK|United Kingdom|Canada|"
        "Australia|England|Scotland|Wales|Northern Ireland"
    ).split("|")
}
STATE_CODES = set(
    "AL AK AZ AR CA CO CT DE FL GA HI ID IL IN IA KS KY LA ME MD MA MI MN MS MO MT "
    "NE NV NH NJ NM NY NC ND OH OK OR PA RI SC SD TN TX UT VT VA WA WV WI WY".split()
)
NAME_LABEL = (
    r"patient(?:'s)?\s+name|full\s+name|relative(?:'s)?(?:\s+name)?|"
    r"(?:mother|father|spouse|husband|wife|guardian)(?:'s)?(?:\s+name)?|"
    r"next\s+of\s+kin|emergency\s+contact(?:\s+name)?|"
    r"employer(?:\s+name)?|company(?:\s+name)?|name"
)
GEO_LABEL = (
    r"(?:home|patient|residential|mailing)?\s*address|city|county|town|village|"
    r"zip(?:\s+code)?|postal\s+code|pin\s*code"
)
DATE_LABEL = (
    r"date\s+of\s+birth|dob|birth\s*date|admission(?:\s+date)?|"
    r"discharge(?:\s+date)?|appointment(?:\s+date)?|visit\s+date|date"
)
PHONE_LABEL = r"(?:phone|telephone|mobile|cell|tel|contact\s+number)(?:\s*(?:number|no\.?))?"
SSN_LABEL = r"ssn|social[ \t]+security(?:[ \t]+(?:number|no\.?))?"
ID_LABEL = (
    r"mrn|medical[ \t]+record(?:[ \t]+(?:number|no\.?|id))?|patient[ \t]+id|"
    r"uhid|health[ \t]+id|insurance[ \t]+(?:id|number)|member[ \t]+id|"
    r"aadhaar(?:[ \t]+(?:number|no\.?))?|passport(?:[ \t]+(?:number|no\.?))?"
)
OTHER_LABEL = (
    r"age|sex|gender|diagnosis|assessment|medications?|allergies|notes|plan|dose|"
    r"symptoms?|treatment|state|country|doctor|physician|provider|consultant|"
    r"weight|height|bp"
)
ALL_LABELS = (
    rf"{NAME_LABEL}|{GEO_LABEL}|{DATE_LABEL}|{PHONE_LABEL}|{SSN_LABEL}|{ID_LABEL}|{OTHER_LABEL}"
)
FIELD = re.compile(
    rf"(?im)(?<!\w)(?P<label>{ALL_LABELS}|patient)\s*[:=]\s*",
)
NAME_FIELD_WITHOUT_COLON = re.compile(
    r"(?im)^(?P<label>patient\s+name|full\s+name|employer\s+name)\s+(?P<value>[^\n|;]+)"
)
HONORIFIC_NAME_FIELD = re.compile(
    r"(?im)^[ \t]*mr\.?[ \t]*/[ \t]*mrs\.?[ \t:._=-]*(?P<value>[^\n|;]+)"
)
CONTEXT_DATE = re.compile(
    r"(?i)(?<!\w)(?:date[ \t]+of[ \t]+birth|dob|birth[ \t]*date|"
    r"admission(?:[ \t]+date)?|discharge(?:[ \t]+date)?|appointment(?:[ \t]+date)?|"
    r"visit[ \t]+date|date|from|until|to)[ \t:._=-]*"
    r"(?P<value>\d[\dOIl|/ .-]{3,28})"
)
SSN = re.compile(r"(?<!\w)\d{3}[ -]\d{2}[ -]\d{4}(?!\w)")
IDENTIFIER_FIELD = re.compile(
    rf"(?im)(?<!\w)(?P<label>{SSN_LABEL}|{ID_LABEL})(?:[ \t:._=#-]+|(?=\d))"
    r"(?P<value>[A-Z0-9*][A-Z0-9*/-]{3,})(?!\w)"
)
MONTH = (
    r"(?:Jan(?:uary)?|Feb(?:ruary)?|Mar(?:ch)?|Apr(?:il)?|May|Jun(?:e)?|"
    r"Jul(?:y)?|Aug(?:ust)?|Sep(?:t(?:ember)?)?|Oct(?:ober)?|Nov(?:ember)?|Dec(?:ember)?)"
)
DATES = [
    re.compile(r"(?<![\w./-])(?:19|20)\d{2}[-/.]\d{1,2}[-/.]\d{1,2}(?![\w./-])"),
    re.compile(r"(?<![\w./-])\d{1,2}[-/.]\d{1,2}[-/.](?:\d{4}|\d{2})(?![\w./-])"),
    re.compile(rf"\b{MONTH}\.?[ \t]+\d{{1,2}}(?:st|nd|rd|th)?(?:,?[ \t]+\d{{4}})?\b", re.I),
    re.compile(rf"\b\d{{1,2}}(?:st|nd|rd|th)?[- \t]+{MONTH}\.?(?:[-, \t]+\d{{2,4}})?\b", re.I),
    re.compile(rf"\b{MONTH}\.?[ \t]+(?:19|20)\d{{2}}\b", re.I),
]
PHONE = re.compile(
    r"(?<!\w)(?:\+\d{1,3}[ .-]?)?(?:\(?\d{2,4}\)?[ .-]?){2,4}\d{2,4}"
    r"(?:[ \t]*(?:ext\.?|x)[ \t]*\d{1,6})?(?!\w)",
    re.I,
)
STREET = re.compile(
    r"\b\d{1,6}[A-Za-z]?[ \t]+(?:[\w'.-]+[ \t]+){0,6}"
    r"(?:Street|St|Road|Rd|Avenue|Ave|Lane|Ln|Drive|Dr|Boulevard|Blvd|"
    r"Court|Ct|Way|Place|Pl|Crescent|Terrace|Nagar|Marg)\b\.?"
    r"(?:[ \t]*,?[ \t]*(?:Apt|Apartment|Unit|Suite|Flat|#)\.?[ \t]*[\w-]+)?",
    re.I,
)
YEAR = re.compile(r"(?:18|19|20|21)\d{2}")
PROVIDER = re.compile(r"(?i)\b(?:doctor|physician|provider|consultant|dr\.)\s*:?\s*$")
PERSON_CONTEXT = re.compile(
    r"(?i)\b(?:patient|relative|mother|father|spouse|guardian|husband|wife|"
    r"mr\.?|mrs\.?|ms\.?|miss|master)[ \t:,.]*$"
)
LOCATION_CONTEXT = re.compile(
    r"(?i)\b(?:address|city|county|town|village|lives? in|lives? at|from|born in|in)\b"
)
# NER trained on general prose mistakes drug names, OCR-corrupted instructions,
# and laboratory headings for people. Clinical context is not evidence of a name.
DOSE = re.compile(r"\b\d+(?:\.\d+)?[ \t]*(?:mg|mcg|g|ml|units?|iu)\b", re.I)
CLINICAL_HEADING = re.compile(
    r"(?i)^\s*(?:(?:total|serum|free|differential|absolute)[ \t]+)?"
    r"(?:ha?ematology|ha?emoglobin|wbc|rbc|platelet|glucose|electrolytes|"
    r"sodium|potassium|chloride|bicarbonate|creatinine|urea|cholesterol|"
    r"thyroid|lipid|pancreatic|bilirubin|amylase|lipase|bp|b\.p\.|hr|spo2|"
    r"temp|temperature|weight|height|hba1c|pcv|esr|rbs|fbs|ppbs|"
    r"tsh|sgot|sgpt|hdl|ldl|vldl|tgl|lft|rft|rf)\b"
)
CLINICAL_CLAUSE = re.compile(
    r"(?i)\b(?:reports?|presents? with|complains? of|denies|has|takes?|"
    r"was (?:given|prescribed|started)|is (?:taking|a\b)|"
    r"diagnosis|assessment|medications?|allergies|symptoms?|treatment|dose|bp|height|weight)\b"
)


def name_value_end(text: str, start: int, end: int) -> int:
    """Stop a demographic value before an adjacent clinical clause."""
    # NER can include the next field's label (e.g. "Jonathan DOB") while
    # stopping just before its colon. Search beyond the proposed entity end so
    # that label is still recognized as a boundary.
    next_field = FIELD.search(text, start)
    if next_field and next_field.start() < end:
        end = next_field.start()
    boundary = CLINICAL_CLAUSE.search(text, start, end)
    if boundary:
        end = boundary.start()
    while end > start and text[end - 1] in " ,\t":
        end -= 1
    return end


def plausible_numeric_date(value: str) -> bool:
    parts = re.split(r"[-/.]", value)
    if len(parts) != 3 or not all(part.isdigit() for part in parts):
        return True
    if len(parts[0]) == 4:
        # Preserve masking for recognizable ISO dates with OCR digit errors.
        return True
    a, b, year = map(int, parts)
    year = year + 2000 if year < 100 else year
    for day, month in ((a, b), (b, a)):
        try:
            date(year, month, day)
            return True
        except ValueError:
            pass
    return False


def plausible_phone_layout(value: str) -> bool:
    core = re.split(r"(?i)(?:ext\.?|x)", value)[0]
    groups = re.findall(r"\d+", core)
    if len(groups) == 1:
        return 10 <= len(groups[0]) <= 15
    if len(groups) >= 4 and len(groups[0]) <= 3:
        groups = groups[1:]  # International country code.
    # Reject decimal measurements/reference ranges such as 1.1370.35-5.50.
    return len(groups) in {2, 3} and all(len(g) >= 2 for g in groups) and len(groups[-1]) >= 3


class PhiDetector:
    def __init__(self, nlp=None):
        if nlp is None:
            import spacy

            nlp = spacy.load("en_core_web_sm", disable=["parser", "lemmatizer"])
        self.nlp = nlp

    def analyze(self, text: str, lines: list[Line] | None = None) -> list[Entity]:
        found: list[Entity] = []
        rows = rows_for(text, lines)
        form_names = form_name_spans(rows)
        provider_regions = provider_spans(rows, form_names)

        def add(kind, start, end, source):
            while start < end and (text[start].isspace() or text[start] in ":=|"):
                start += 1
            while end > start and (text[end - 1].isspace() or text[end - 1] in ";|"):
                end -= 1
            if end > start and not any(a < end and b > start for a, b in provider_regions):
                found.append(
                    Entity(kind=kind, text=text[start:end], start=start, end=end, source=source)
                )

        for start, end in form_names:
            add("NAME", start, end, "patient-form")
        fields = list(FIELD.finditer(text))
        for index, match in enumerate(fields):
            label = match.group("label").strip().casefold()
            start = match.end()
            next_label = fields[index + 1].start() if index + 1 < len(fields) else len(text)
            # A separate OCR box may put the value on the next text line. FIELD
            # consumes that whitespace, but a following label is never a value.
            end = min(next_label, text.find("\n", start) if "\n" in text[start:] else len(text))
            for delimiter in ("|", ";"):
                stop = text.find(delimiter, start, end)
                if stop >= 0:
                    end = stop
            value = text[start:end].strip()
            if not value:
                continue
            if label == "patient" or re.fullmatch(NAME_LABEL, label, re.I):
                end = name_value_end(text, start, end)
                value = text[start:end]
                if re.search(r"[A-Za-z]", value):
                    add("NAME", start, end, "field")
            elif re.fullmatch(GEO_LABEL, label, re.I):
                if label in {"city", "county", "town", "village"}:
                    add("GEOGRAPHIC", start, end, "field")
                else:
                    self._add_geography(text, start, end, add)
            elif re.fullmatch(PHONE_LABEL, label, re.I):
                if len(re.sub(r"\D", "", value)) >= 5:
                    add("PHONE", start, end, "field")
            elif re.fullmatch(DATE_LABEL, label, re.I):
                if not YEAR.fullmatch(value) and re.search(r"\d", value):
                    add("DATE", start, end, "field")
            elif re.fullmatch(SSN_LABEL, label, re.I):
                if len(re.sub(r"[^\dXx*]", "", value)) >= 4:
                    add("SSN", start, end, "field")
            elif re.fullmatch(ID_LABEL, label, re.I):
                if re.search(r"\d", value):
                    add("IDENTIFIER", start, end, "field")

        for pattern in (NAME_FIELD_WITHOUT_COLON, HONORIFIC_NAME_FIELD):
            for match in pattern.finditer(text):
                start, end = match.span("value")
                if re.search(r"[A-Za-z]", text[start:end]):
                    add("NAME", start, name_value_end(text, start, end), "field")
        for match in CONTEXT_DATE.finditer(text):
            value = match.group("value").strip(" .-")
            digits = re.sub(r"\D", "", value)
            # OCR often reads handwritten slashes as 1 or |. Mask the raw span
            # in a date field without inventing a normalized date/transcription.
            has_year = re.search(r"(?:18|19|20|21)\d{2}$", value)
            separators = len(re.findall(r"[/|.-]", value))
            if len(digits) >= 5 and not YEAR.fullmatch(value) and (has_year or separators >= 2):
                add("DATE", match.start("value"), match.start("value") + len(value), "date-field")
        for match in SSN.finditer(text):
            add("SSN", *match.span(), "ssn-pattern")
        for match in IDENTIFIER_FIELD.finditer(text):
            if re.search(r"\d", match.group("value")):
                kind = (
                    "SSN" if re.fullmatch(SSN_LABEL, match.group("label"), re.I) else "IDENTIFIER"
                )
                add(kind, *match.span("value"), "identifier-field")
        for pattern in DATES:
            for match in pattern.finditer(text):
                if plausible_numeric_date(match.group()):
                    add("DATE", *match.span(), "pattern")
        for match in STREET.finditer(text):
            if not DOSE.search(match.group()):
                add("GEOGRAPHIC", *match.span(), "pattern")
        for match in re.finditer(r"\b\d{5}-\d{4}\b", text):
            add("GEOGRAPHIC", *match.span(), "pattern")
        for match in PHONE.finditer(text):
            digits = re.sub(r"\D", "", match.group())
            # Short, unlabelled digit sequences are often laboratory results.
            # Seven-digit local numbers are still recognized in Phone fields.
            if (
                10 <= len(digits) <= 15
                and plausible_phone_layout(match.group())
                and not any(
                    item.kind == "DATE" and item.start < match.end() and item.end > match.start()
                    for item in found
                )
            ):
                add("PHONE", *match.span(), "pattern")
        for region in ("US", "IN"):
            for match in phonenumbers.PhoneNumberMatcher(text, region):
                if plausible_phone_layout(match.raw_string) and not any(
                    e.kind == "DATE" and e.start < match.end and e.end > match.start for e in found
                ):
                    add("PHONE", match.start, match.end, "phone-number")

        # Process OCR lines independently. Document-level NER can join a name
        # with the next line's field label and misclassify clinical instructions.
        offset = 0
        address_context = 0
        for line_text, doc in zip(
            text.splitlines(keepends=True),
            self.nlp.pipe(text.splitlines(keepends=True)),
            strict=True,
        ):
            clinical_heading = bool(CLINICAL_HEADING.search(line_text))
            dose = DOSE.search(line_text)
            clinical_clause = CLINICAL_CLAUSE.search(line_text)
            location_context = bool(LOCATION_CONTEXT.search(line_text) or address_context)
            for ent in doc.ents:
                start, end = offset + ent.start_char, offset + ent.end_char
                # Explicit demographic fields and repeated known identifiers are
                # handled separately, including names adjacent to medication text.
                clinical = clinical_heading or (
                    dose is not None
                    and (clinical_clause is None or ent.start_char >= clinical_clause.start())
                )
                if ent.label_ == "PERSON":
                    prefix = line_text[max(0, ent.start_char - 30) : ent.start_char]
                    is_name = len(ent.text.split()) >= 2 or PERSON_CONTEXT.search(prefix)
                    if is_name and not clinical and not PROVIDER.search(prefix):
                        bounded_end = name_value_end(line_text, ent.start_char, ent.end_char)
                        add("NAME", start, offset + bounded_end, "ner")
                elif (
                    ent.label_ in {"GPE", "LOC"}
                    and location_context
                    and not clinical
                    and not is_state_or_country(ent.text)
                ):
                    self._add_geography(
                        text, start, end, lambda kind, a, b, _: add(kind, a, b, "ner")
                    )
            # Postal lines can be in a separate OCR region from the street.
            has_location = any(
                e.kind == "GEOGRAPHIC" and offset <= e.start < offset + len(line_text)
                for e in found
            )
            if has_location:
                address_context = 2
            else:
                address_context = max(0, address_context - 1)
            for match in re.finditer(r"\b\d{5}(?:-\d{4})?\b|\b\d{6}\b", line_text):
                prefix = line_text[: match.start()].strip(" ,")
                last_word = prefix.split()[-1] if prefix else ""
                if has_location or is_state_or_country(prefix) or last_word in STATE_CODES:
                    add("GEOGRAPHIC", offset + match.start(), offset + match.end(), "postal-line")
            offset += len(line_text)

        # Repeated patient/relative/employer names and locations remain PHI in
        # unlabeled narrative, even when NER only recognizes the labeled instance.
        for ent in list(found):
            if ent.kind in {"NAME", "GEOGRAPHIC"} and len(ent.text.strip()) >= 3:
                pattern = r"(?<!\w)" + r"\s+".join(map(re.escape, ent.text.split())) + r"(?!\w)"
                for match in re.finditer(pattern, text, re.I):
                    add(ent.kind, *match.span(), ent.source)
        # Dates remain useful context (including rejecting false phone matches),
        # but this application's current masking policy explicitly keeps them.
        # Subtract their spans before merging so a broad name/NER span cannot
        # accidentally reintroduce a date mask under another category.
        dates = [(e.start, e.end) for e in found if e.kind == "DATE"]
        retained = []
        for entity in found:
            if entity.kind == "DATE":
                continue
            parts = [(entity.start, entity.end)]
            for a, b in dates:
                parts = [
                    piece
                    for start, end in parts
                    for piece in ((start, min(end, a)), (max(start, b), end))
                    if piece[0] < piece[1]
                ]
            for start, end in parts:
                value = text[start:end]
                if value.strip(" :;,=|\t\n"):
                    retained.append(
                        Entity(
                            kind=entity.kind, text=value, start=start, end=end, source=entity.source
                        )
                    )
        return merge_entities(retained, text)

    @staticmethod
    def _add_geography(text, start, end, add):
        value = text[start:end]
        if is_state_or_country(value.strip()):
            return
        # Keep state/country segments in comma-separated postal addresses.
        for segment in re.finditer(r"[^,]+", value):
            raw = segment.group().strip()
            if not raw or is_state_or_country(raw):
                continue
            state_zip = re.fullmatch(r"([A-Za-z ]+)\s+(\d{5}(?:-\d{4})?|\d{6})", raw)
            if state_zip and is_state_or_country(state_zip.group(1)):
                offset = value.find(state_zip.group(2), segment.start())
                add("GEOGRAPHIC", start + offset, start + offset + len(state_zip.group(2)), "field")
            else:
                add("GEOGRAPHIC", start + segment.start(), start + segment.end(), "field")


def is_state_or_country(value: str) -> bool:
    return value.casefold() in STATE_NAMES or value in STATE_CODES


def merge_entities(entities: list[Entity], text: str) -> list[Entity]:
    merged: list[Entity] = []
    for item in sorted(entities, key=lambda e: (e.start, -(e.end - e.start))):
        if merged and item.start < merged[-1].end:
            previous = merged[-1]
            kind = (
                item.kind
                if item.end - item.start > previous.end - previous.start
                else previous.kind
            )
            end = max(previous.end, item.end)
            merged[-1] = Entity(
                kind=kind,
                text=text[previous.start : end],
                start=previous.start,
                end=end,
                source=previous.source,
            )
        else:
            merged.append(item)
    return merged


def masked_text(text: str, entities: list[Entity]) -> str:
    for entity in reversed(entities):
        text = text[: entity.start] + f"[{entity.kind}]" + text[entity.end :]
    return text
