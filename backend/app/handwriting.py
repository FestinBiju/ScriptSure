"""Local TrOCR line recognition with reviewable, geometry-preserving edits."""

import math
import re
import threading
from dataclasses import dataclass, replace
from difflib import SequenceMatcher

import cv2
import numpy as np
from PIL import Image, ImageDraw, ImageOps

from .detection import source_box
from .layout import PURE_LABEL, FieldArea
from .phi import DATES, FIELD
from .refinement import Target, apply_readings
from .schemas import HandwritingReview, Word


@dataclass
class Reading:
    text: str
    confidence: float
    truncated: bool = False


@dataclass
class CropTarget:
    line_index: int
    start: int
    end: int
    polygon: list
    kind: str
    original: str
    confidence: float


class TrOCRReader:
    """Download public weights once, then run inference locally on RGB crops."""

    def __init__(self, settings):
        import torch
        from transformers import TrOCRProcessor, VisionEncoderDecoderModel

        if settings.threads < 1 or settings.trocr_batch_size < 1:
            raise ValueError("OCR thread and TrOCR batch counts must be positive")
        torch.set_num_threads(settings.threads)
        self.torch = torch
        self.device = torch.device(settings.trocr_device)
        self.settings = settings
        self._lock = threading.Lock()
        common = {
            "cache_dir": str(settings.model_dir / "trocr"),
            "revision": settings.trocr_revision,
            "trust_remote_code": False,
        }
        self.processor = TrOCRProcessor.from_pretrained(
            settings.trocr_model, use_fast=False, **common
        )
        self.model = (
            VisionEncoderDecoderModel.from_pretrained(settings.trocr_model, **common)
            .to(self.device)
            .eval()
        )
        self.name = f"TrOCR ({settings.trocr_model})"
        # Exercise preprocessing and generation before the API reports readiness.
        sample = Image.new("RGB", (200, 48), "white")
        ImageDraw.Draw(sample).text((8, 12), "Warmup", fill="black")
        self.read([sample])

    def read(self, crops: list[Image.Image]) -> list[Reading]:
        readings = []
        with self._lock, self.torch.inference_mode():
            for start in range(0, len(crops), self.settings.trocr_batch_size):
                batch = [
                    crop.convert("RGB")
                    for crop in crops[start : start + self.settings.trocr_batch_size]
                ]
                pixels = self.processor(images=batch, return_tensors="pt").pixel_values
                generated = self.model.generate(
                    pixels.to(self.device),
                    do_sample=False,
                    num_beams=1,
                    max_new_tokens=self.settings.trocr_max_tokens,
                    return_dict_in_generate=True,
                    output_scores=True,
                )
                values = self.processor.batch_decode(generated.sequences, skip_special_tokens=True)
                scores = self.model.compute_transition_scores(
                    generated.sequences, generated.scores, normalize_logits=True
                )
                tokens = generated.sequences[:, -scores.shape[1] :]
                special = set(self.processor.tokenizer.all_special_ids)
                eos = self.model.generation_config.eos_token_id
                eos = {eos} if isinstance(eos, int) else set(eos or [])
                for row, value in enumerate(values):
                    ids = tokens[row].tolist()
                    relevant = [i for i, token in enumerate(ids) if token not in special]
                    confidence = (
                        float(scores[row, relevant].mean().exp().cpu()) if relevant else 0.0
                    )
                    readings.append(
                        Reading(
                            " ".join(value.split()),
                            confidence,
                            truncated=not any(token in eos for token in ids),
                        )
                    )
        return readings


def crop_line(image: Image.Image, polygon) -> Image.Image:
    """Rectify the detector's quadrilateral, never crop by character estimates."""
    from .pipeline import padded_box

    padded_box(polygon, image.size)  # Validate before handing coordinates to OpenCV.
    points = np.asarray(polygon, dtype=np.float32)
    width = max(np.linalg.norm(points[1] - points[0]), np.linalg.norm(points[2] - points[3]))
    height = max(np.linalg.norm(points[3] - points[0]), np.linalg.norm(points[2] - points[1]))
    w, h = max(1, math.ceil(width)), max(1, math.ceil(height))
    target = np.float32([[0, 0], [w - 1, 0], [w - 1, h - 1], [0, h - 1]])
    matrix = cv2.getPerspectiveTransform(points, target)
    crop = cv2.warpPerspective(
        np.asarray(image.convert("RGB")),
        matrix,
        (w, h),
        borderMode=cv2.BORDER_CONSTANT,
        borderValue=(255, 255, 255),
    )
    return Image.fromarray(crop)


def targets_for(lines, fields, settings):
    targets = []
    for area in fields:
        if area.line_index is None or not area.polygon:
            continue
        line = lines[area.line_index]
        start, end = area.start - line.start, area.end - line.start
        words = [w for w in line.words if w.start < end and w.end > start]
        confidence = min(
            [line.confidence] + [w.confidence for w in words if w.confidence is not None]
        )
        if (
            confidence >= 0.98
            and settings.trocr_route != "all"
            and settings.pipeline_mode != "beta"
        ):
            continue
        targets.append(
            CropTarget(
                area.line_index,
                start,
                end,
                area.polygon,
                area.kind,
                line.text[start:end],
                confidence,
            )
        )
    covered = {t.line_index for t in targets}
    for index, line in enumerate(lines):
        if index in covered or PURE_LABEL.fullmatch(line.text.strip()) or FIELD.search(line.text):
            continue
        if (
            line.confidence < settings.handwriting_confidence
            or settings.trocr_route == "all"
            or (settings.pipeline_mode == "beta" and line.provenance != "page")
        ):
            targets.append(
                CropTarget(
                    index, 0, len(line.text), line.polygon, "TEXT", line.text, line.confidence
                )
            )
    # Prioritize PHI fields, then unreadable/low-confidence clinical lines.
    targets.sort(key=lambda t: (t.kind == "TEXT", t.confidence, t.line_index, t.start))
    chosen = []
    for target in targets:
        if not any(
            t.line_index == target.line_index
            and (
                t.start < target.end
                and t.end > target.start
                or t.start == target.start == t.end == target.end
            )
            for t in chosen
        ):
            chosen.append(target)
    return chosen[: settings.trocr_max_lines], len(chosen) > settings.trocr_max_lines


def safe_reading(target: CropTarget, reading: Reading, settings):
    """Scores from different model families are not directly comparable."""
    if (
        not reading.text
        or reading.truncated
        or not math.isfinite(reading.confidence)
        or reading.confidence < settings.trocr_min_confidence
    ):
        return False
    if target.confidence >= 0.94:
        return False  # Keep a confident first reading; show disagreement for review.
    if settings.pipeline_mode == "beta":
        # Whole numeric tokens, not substring membership: 5 is not preserved by 15.
        numbers = re.findall(r"\d+(?:[.,/]\d+)*", target.original)
        revised_numbers = re.findall(r"\d+(?:[.,/]\d+)*", reading.text)
        if numbers and numbers != revised_numbers:
            return False
    # The handwriting reader must not turn a clinical instruction into a new
    # demographic label, or change a clearly printed date in a mixed line.
    if FIELD.search(reading.text) or PURE_LABEL.fullmatch(reading.text.strip()):
        return False
    if target.kind == "TEXT" and target.original.strip():
        # Autoregressive readers can produce a fluent, high-score hallucination
        # on medical shorthand. General clinical rewrites need support from the
        # first reading and must preserve its numeric observations/doses.
        original = re.sub(r"\W", "", target.original.casefold())
        revised = re.sub(r"\W", "", reading.text.casefold())
        if SequenceMatcher(None, original, revised).ratio() < 0.5:
            return False
        numbers = re.findall(r"\d+(?:[.,/]\d+)*", target.original)
        if any(number not in reading.text for number in numbers):
            return False
    for pattern in DATES:
        if pattern.search(target.original):
            # TrOCR has no internal word alignment. Rewriting a mixed crop
            # would join a retained date to sensitive text in one mask unit.
            return False
    # Long repeated generations are a common autoregressive failure mode.
    if re.search(r"\b(\w+)(?:\s+\1){3,}\b", reading.text, re.I):
        return False
    return True


class HandwritingRecognizer:
    def __init__(self, settings, reader=None):
        if settings.trocr_route not in {"uncertain", "all"}:
            raise ValueError("TROCR_ROUTE must be uncertain or all")
        if settings.trocr_max_lines < 1:
            raise ValueError("TROCR_MAX_LINES must be positive")
        self.settings = settings
        self.reader = reader if reader is not None else TrOCRReader(settings)
        self.name = self.reader.name

    def recognize(self, image, text, lines, entities, fields: list[FieldArea]):
        targets, limited = targets_for(lines, fields, self.settings)
        notes = []
        if limited:
            notes.append("The handwriting line limit was reached; remaining text uses PP-OCRv6.")
        if not targets:
            return lines, entities, [], notes
        crops = [crop_line(image, t.polygon) for t in targets]
        readings = self.reader.read(crops)
        if len(readings) != len(targets):
            raise ValueError("Incomplete handwriting recognition")
        variants = {}
        if self.settings.pipeline_mode == "beta":
            indices = [
                i
                for i, (target, reading) in enumerate(zip(targets, readings, strict=True))
                if reading.text != target.original
            ][: self.settings.beta_max_variants]
            if indices:
                padded = [
                    ImageOps.expand(crops[i], border=max(3, crops[i].height // 8), fill="white")
                    for i in indices
                ]
                try:
                    values = self.reader.read(padded)
                    if len(values) != len(indices):
                        raise ValueError("Incomplete variant recognition")
                    variants = dict(zip(indices, values, strict=True))
                except Exception:
                    notes.append(
                        "Additional handwriting checks were unavailable; verify disagreements."
                    )
        edits, reviews = [], []
        for index, (target, reading) in enumerate(zip(targets, readings, strict=True)):
            if reading.text == target.original:
                continue
            applied = safe_reading(target, reading, self.settings)
            if self.settings.pipeline_mode == "beta":
                variant = variants.get(index)
                applied = (
                    applied
                    and variant is not None
                    and variant.text.casefold() == reading.text.casefold()
                    and safe_reading(target, variant, self.settings)
                )
            reason = (
                "TrOCR read this uncertain crop; compare the transcription with the image."
                if applied
                else "TrOCR disagreed or its reading was uncertain; the PP-OCRv6 text was kept."
            )
            review = HandwritingReview(
                kind=target.kind,
                original=target.original,
                reading=(reading.text if applied else target.original),
                alternatives=([reading.text] if reading.text and not applied else []),
                applied=applied,
                reason=reason,
                region_id=lines[target.line_index].region_id,
                box=(
                    source_box(target.polygon, image.size)
                    if self.settings.pipeline_mode == "beta"
                    else None
                ),
            )
            if self.settings.pipeline_mode == "beta" and not applied and index in variants:
                other = variants[index].text
                if other and other not in {review.original, *review.alternatives}:
                    review.alternatives.append(other)
            reviews.append(review)
            if applied:
                edits.append((target, review, reading.confidence))

        patches = [
            (
                Target(
                    t.kind,
                    lines[t.line_index].start + t.start,
                    lines[t.line_index].start + t.end,
                    t.original,
                    t.confidence,
                    t.polygon,
                ),
                r,
            )
            for t, r, _ in edits
        ]
        # If a whole-line crop overlaps just part of a known identifier, exact
        # character alignment is lost. Carry sensitivity to the complete new
        # crop rather than leaving a stale partial span in masked_text.
        expanded = []
        for entity in entities:
            start, end = entity.start, entity.end
            for patch, _ in patches:
                if patch.start < end and patch.end > start:
                    start, end = min(start, patch.start), max(end, patch.end)
            expanded.append(entity.model_copy(update={"start": start, "end": end}))
        _, rebased = apply_readings(text, expanded, patches)
        revised = []
        for index, line in enumerate(lines):
            changes = sorted(
                [(t, r, score) for t, r, score in edits if t.line_index == index],
                key=lambda edit: edit[0].start,
            )
            if not changes:
                revised.append(replace(line))
                continue
            value = line.text
            for target, review, _ in reversed(changes):
                value = value[: target.start] + review.reading + value[target.end :]

            def shift(position):
                return position + sum(
                    len(r.reading) - (t.end - t.start) for t, r, _ in changes if t.end <= position
                )

            words = [
                replace(w, start=shift(w.start), end=shift(w.end))
                for w in line.words
                if not any(t.start < w.end and t.end > w.start for t, _, _ in changes)
            ]
            for target, review, score in changes:
                # One crop is one geometric unit. TrOCR has no word boxes, so
                # never distribute its generated words across estimated widths.
                before = sum(
                    len(r.reading) - (t.end - t.start)
                    for t, r, _ in changes
                    if t.end <= target.start and t is not target
                )
                start = target.start + before
                words.append(
                    Word(review.reading, start, start + len(review.reading), target.polygon, score)
                )
            revised.append(
                replace(
                    line,
                    text=value,
                    words=sorted(words, key=lambda w: w.start),
                    confidence=min(line.confidence, *(s for _, _, s in changes)),
                )
            )
        return revised, rebased, reviews, notes
