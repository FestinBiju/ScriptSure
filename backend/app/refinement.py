"""Re-read uncertain name/date crops without changing image-mask coordinates."""

import math
import re
from collections import defaultdict
from dataclasses import dataclass
from datetime import date

import cv2
import numpy as np

from .context import form_name_spans, provider_spans, rows_for
from .phi import CONTEXT_DATE, YEAR
from .schemas import HandwritingReview


@dataclass
class Target:
    kind: str
    start: int
    end: int
    original: str
    confidence: float
    polygon: list


@dataclass
class Reading:
    text: str
    confidence: float
    model: str


def date_readings(value):
    """Valid date interpretations, allowing a slash to have been read as 1/I/l.

    Multiple valid interpretations remain ambiguous. Never guess missing digits,
    swap a day/month, change the year, or correct a clinical numeric value.
    """
    value = re.sub(r"\s", "", value)
    readings = {}
    for first_width in (1, 2):
        for second_width in (1, 2):
            pattern = (
                rf"(\d{{{first_width}}})([/|Il1.-])"
                rf"(\d{{{second_width}}})([/|Il1.-])((?:18|19|20|21)\d{{2}})"
            )
            match = re.fullmatch(pattern, value)
            if not match:
                continue
            first, sep1, second, sep2, year = match.groups()
            a, b, y = int(first), int(second), int(year)
            valid = False
            for day, month in ((a, b), (b, a)):
                try:
                    date(y, month, day)
                    valid = True
                except ValueError:
                    pass
            if valid:
                readings[f"{a}/{b}/{y}"] = sep1 in "1Il|" or sep2 in "1Il|"
    return readings


def explicit_date(value):
    return bool(
        re.fullmatch(r"\d{1,2}[/.-]\d{1,2}[/.-]\d{4}", value.strip())
        and len(date_readings(value)) == 1
    )


def targets_for(text, lines, entities, maximum=8):
    rows = rows_for(text, lines)
    providers = provider_spans(rows, form_name_spans(rows))
    spans = [(e.kind, e.start, e.end) for e in entities if e.kind == "NAME"]
    for match in CONTEXT_DATE.finditer(text):
        value = match.group("value").rstrip(" .-")
        if len(re.sub(r"\D", "", value)) >= 5 and not YEAR.fullmatch(value):
            spans.append(("DATE", match.start("value"), match.start("value") + len(value)))
    targets = []
    for kind, start, end in sorted(set(spans), key=lambda item: item[1]):
        if any(a < end and b > start for a, b in providers):
            continue
        for line in lines:
            a, b = max(start, line.start), min(end, line.end)
            if a >= b:
                continue
            left, right = a - line.start, b - line.start
            words = [w for w in line.words if w.start < right and w.end > left]
            # Re-reading must not consume neighbouring clinical text or labels.
            if not words or any(w.start < left or w.end > right for w in words):
                continue
            covered = {i for w in words for i in range(w.start, w.end)}
            if any(i not in covered for i in range(left, right) if not line.text[i].isspace()):
                continue
            confidence = min(
                line.confidence,
                *(w.confidence if w.confidence is not None else line.confidence for w in words),
            )
            value = text[a:b]
            if (kind == "NAME" and confidence >= 0.94) or (kind == "DATE" and explicit_date(value)):
                continue
            if len(value) > 80 or len(value.split()) > 8:
                continue
            if left == 0 and right == len(line.text):
                polygon = line.polygon
            elif len(words) == 1:
                polygon = words[0].polygon
            else:
                points = [p for w in words for p in w.polygon]
                x0, y0 = min(p[0] for p in points), min(p[1] for p in points)
                x1, y1 = max(p[0] for p in points), max(p[1] for p in points)
                polygon = [[x0, y0], [x1, y0], [x1, y1], [x0, y1]]
            if targets and targets[-1].end > a:
                continue
            targets.append(Target(kind, a, b, value, confidence, polygon))
    return targets[:maximum]


def variants(crop):
    """Recognition-only alternatives; the uploaded/output pixels are untouched."""
    gray = cv2.cvtColor(crop, cv2.COLOR_BGR2GRAY)
    padding = max(3, min(20, math.ceil(crop.shape[0] * 0.2)))
    padded = cv2.copyMakeBorder(
        crop, padding, padding, padding, padding, cv2.BORDER_CONSTANT, value=(255, 255, 255)
    )
    binary = np.where(gray < 140, 0, 255).astype(np.uint8)
    rule = cv2.morphologyEx(
        (gray < 180).astype(np.uint8) * 255,
        cv2.MORPH_OPEN,
        np.ones((1, max(30, crop.shape[1] // 2)), np.uint8),
    )
    cleaned = gray.copy()
    cleaned[rule > 0] = 255
    return [
        crop,
        padded,
        cv2.cvtColor(binary, cv2.COLOR_GRAY2BGR),
        cv2.cvtColor(cleaned, cv2.COLOR_GRAY2BGR),
    ]


def select_reading(target, readings):
    groups = defaultdict(dict)
    spellings, inferred = {}, {}
    for reading in readings:
        value = reading.text.strip(" \t\r\n;,:")
        if reading.confidence < 0.72:
            continue
        if target.kind == "DATE":
            options = date_readings(value)
            if len(options) != 1:
                continue
            value, is_inferred = next(iter(options.items()))
            inferred[value.casefold()] = inferred.get(value.casefold(), False) or is_inferred
        elif not re.fullmatch(r"[A-Za-z][A-Za-z .’'-]*", value):
            continue
        elif not 0.5 <= len(value) / max(1, len(target.original)) <= 1.8:
            continue
        key = " ".join(value.casefold().split())
        spellings[key] = value
        groups[key][reading.model] = max(groups[key].get(reading.model, 0), reading.confidence)
    ranked = sorted(
        groups,
        key=lambda key: (len(groups[key]), sum(groups[key].values()) / len(groups[key])),
        reverse=True,
    )
    original_key = " ".join(target.original.casefold().split())
    winner = ranked[0] if ranked else original_key
    models = groups.get(winner, {})
    mean_score = sum(models.values()) / len(models) if models else 0
    threshold = max(0.82, target.confidence + 0.02) if target.kind == "NAME" else 0.85
    applied = winner != original_key and len(models) >= 2 and mean_score >= threshold
    if target.kind == "DATE":
        original_year = re.search(r"(?:18|19|20|21)\d{2}$", target.original.strip())
        if original_year and not winner.endswith(original_year.group()):
            applied = False
    reading = spellings[winner] if applied else target.original
    alternatives = [
        spellings[k] for k in ranked if k not in {original_key, winner if applied else ""}
    ][:3]
    if not applied and not alternatives:
        return None
    reason = "Readers disagree; compare this field with the image."
    if applied and target.kind == "DATE" and inferred.get(winner):
        reason = (
            "Date separators were inferred from repeated OCR readings; verify against the image."
        )
    elif applied:
        reason = "Multiple readers support this reading; handwriting still needs review."
    return HandwritingReview(
        kind=target.kind,
        original=target.original,
        reading=reading,
        alternatives=alternatives,
        applied=applied,
        reason=reason,
    )


def apply_readings(text, entities, edits):
    patches = [
        (target.start, target.end, review.reading) for target, review in edits if review.applied
    ]
    patches.sort()
    for (a, b, _), (c, _, _) in zip(patches, patches[1:]):
        if b > c:
            raise ValueError("Overlapping transcription changes")
    updated = text
    for start, end, value in reversed(patches):
        updated = updated[:start] + value + updated[end:]

    def shifted(position):
        return position + sum(
            len(value) - (end - start) for start, end, value in patches if end <= position
        )

    rebased = []
    for entity in entities:
        start, end = shifted(entity.start), shifted(entity.end)
        rebased.append(
            entity.model_copy(update={"start": start, "end": end, "text": updated[start:end]})
        )
    return updated, rebased


class HandwritingRefiner:
    def __init__(self, ocr, settings):
        from rapidocr import LangRec, ModelType, OCRVersion, RapidOCR

        self.ocr, self.maximum = ocr, settings.max_refinement_fields
        secondary_size = "small" if settings.model_size == "medium" else "medium"
        common = {
            "Global.model_root_dir": str(settings.model_dir),
            "Global.return_word_box": False,
            "Global.log_level": "warning",
            "EngineConfig.onnxruntime.intra_op_num_threads": settings.threads,
            "EngineConfig.onnxruntime.inter_op_num_threads": 1,
        }
        self.engines = [
            (f"v6-{settings.model_size}", ocr.engine),
            (
                f"v6-{secondary_size}",
                RapidOCR(
                    params={
                        **common,
                        "Rec.ocr_version": OCRVersion.PPOCRV6,
                        "Rec.model_type": ModelType(secondary_size),
                    }
                ),
            ),
            (
                "v5-en",
                RapidOCR(
                    params={
                        **common,
                        "Rec.ocr_version": OCRVersion.PPOCRV5,
                        "Rec.model_type": ModelType.MOBILE,
                        "Rec.lang_type": LangRec.EN,
                    }
                ),
            ),
        ]
        # Load both additional recognizers before the API reports readiness.
        warmup = np.full((48, 200, 3), 255, np.uint8)
        for _, engine in self.engines[1:]:
            engine.recognize_txt([warmup])

    def refine(self, image, text, lines, entities):
        targets = targets_for(text, lines, entities, self.maximum)
        if not targets:
            return text, entities, []
        bgr = np.asarray(image.convert("RGB"))[:, :, ::-1].copy()
        crops = self.ocr.engine.crop_text_regions(
            bgr, np.array([t.polygon for t in targets], np.float32)
        )
        inputs = [variant for crop in crops for variant in variants(crop)]
        candidates = [[] for _ in targets]
        # Base detection and all recognition sessions share one lock.
        with self.ocr._lock:
            for name, engine in self.engines:
                output = engine.recognize_txt(inputs)
                if output.txts is None or len(output.txts) != len(inputs):
                    raise ValueError("Incomplete handwriting recognition")
                for index, (value, confidence) in enumerate(
                    zip(output.txts, output.scores, strict=True)
                ):
                    candidates[index // 4].append(Reading(value, float(confidence), name))
        edits = []
        for target, readings in zip(targets, candidates, strict=True):
            readings.append(Reading(target.original, target.confidence, self.engines[0][0]))
            review = select_reading(target, readings)
            if review:
                edits.append((target, review))
        updated, rebased = apply_readings(text, entities, edits)
        return updated, rebased, [review for _, review in edits]
