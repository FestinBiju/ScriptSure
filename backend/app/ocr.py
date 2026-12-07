import threading
from dataclasses import replace
from typing import Any

import numpy as np
from PIL import Image, ImageDraw, ImageFont

from .config import Settings
from .schemas import Line, Word


class LocalOCR:
    """One shared, serialized ONNX session; no document is sent to a remote service."""

    def __init__(self, settings: Settings):
        from rapidocr import ModelType, OCRVersion, RapidOCR

        if settings.model_size not in {"small", "medium", "tiny"}:
            raise ValueError("OCR_MODEL_SIZE must be small, medium, or tiny")
        settings.model_dir.mkdir(parents=True, exist_ok=True)
        self.name = f"PP-OCRv6 {settings.model_size} / ONNX CPU"
        self._lock = threading.Lock()
        self.engine = RapidOCR(
            params={
                "Det.ocr_version": OCRVersion.PPOCRV6,
                "Rec.ocr_version": OCRVersion.PPOCRV6,
                "Det.model_type": ModelType(settings.model_size),
                "Rec.model_type": ModelType(settings.model_size),
                # The unified v6 recognition model includes English.
                "Global.model_root_dir": str(settings.model_dir),
                "Global.return_word_box": True,
                # Keep low-confidence text so PHI is not silently discarded.
                "Global.text_score": 0.0,
                "Global.max_side_len": 3200,
                "Global.log_level": "warning",
                "Det.limit_side_len": 1600,
                "Det.limit_type": "max",
                "EngineConfig.onnxruntime.intra_op_num_threads": settings.threads,
                "EngineConfig.onnxruntime.inter_op_num_threads": 1,
            }
        )
        self._use_cls = self.engine.use_cls
        # Force lazy model loading before readiness is reported.
        warmup = Image.new("RGB", (512, 96), "white")
        ImageDraw.Draw(warmup).text(
            (12, 24),
            "Model warmup 0123456789",
            fill="black",
            font=ImageFont.load_default(size=24),
        )
        self.engine(warmup, use_det=True, use_rec=True)

    def extract(self, image: Image.Image) -> list[Line]:
        """Keep detection geometry even when PP-OCR cannot transcribe a crop.

        RapidOCR's combined call drops empty recognitions. Running the detector
        and recognizer separately preserves those boxes for layout masking and
        the handwriting reader. No geometry comes from generated text.
        """
        with self._lock:
            detected = self.engine(image, use_det=True, use_cls=False, use_rec=False)
            if detected.boxes is None or len(detected.boxes) == 0:
                return []
            return self._recognize_regions(image, detected.boxes)

    def recognize_regions(self, image: Image.Image, polygons) -> list[Line]:
        """Read independently supplied source polygons, including gold-line diagnostics."""
        if not polygons:
            return []
        with self._lock:
            return self._recognize_regions(image, np.asarray(polygons, dtype=np.float32))

    def detect_regions(self, image: Image.Image):
        """Return source polygons without filtering on recognition success."""
        with self._lock:
            detected = self.engine(image, use_det=True, use_cls=False, use_rec=False)
            return [] if detected.boxes is None else detected.boxes.tolist()

    def _recognize_regions(self, image, boxes):
        # Validate every box, including unreadable ones, before cropping.
        from .pipeline import padded_box

        for box in boxes:
            padded_box(box.tolist(), image.size)
        bgr = np.asarray(image.convert("RGB"))[:, :, ::-1].copy()
        crops = self.engine.crop_text_regions(bgr, boxes)
        # Keep the first reader's orientation handling. In particular,
        # changing it can turn a formerly empty clinical crop into a
        # plausible but incorrect person name.
        recognized_crops = self.engine.cls_and_rotate(crops)[0] if self._use_cls else crops
        output = self.engine.recognize_txt(recognized_crops)
        if output.txts is None or len(output.txts) != len(boxes):
            raise ValueError("Incomplete printed text recognition")
        if len(output.scores) != len(boxes):
            raise ValueError("Incomplete printed text confidence")
        all_words = output.word_results or ()
        lines: list[Line] = []
        for index, (text, score, box) in enumerate(
            zip(output.txts, output.scores, boxes, strict=True)
        ):
            word_row = ()
            if text.strip() and len(all_words) == len(output.txts) and all_words[index]:
                # calc_word_boxes can omit empty rows; calculate one row at a
                # time so an unreadable neighbour cannot shift word geometry.
                row = replace(
                    output,
                    imgs=[crops[index]],
                    txts=(text,),
                    scores=[score],
                    word_results=(all_words[index],),
                )
                mapped = self.engine.calc_word_boxes([crops[index]], np.array([box]), row)
                word_row = mapped[0] if len(mapped) == 1 else ()
            lines.append(
                Line(
                    text=text,
                    confidence=float(score) if text.strip() else 0.0,
                    polygon=box.tolist(),
                    words=align_words(text, word_row),
                )
            )
        return lines


def align_words(text: str, raw_words: Any) -> list[Word]:
    """Only use exact offsets. Unmatched spans fall back to the detected line box."""
    words = []
    cursor = 0
    for value, confidence, polygon in raw_words or ():
        value = str(value)
        if not value.strip():
            continue
        start = text.find(value, cursor)
        if start < 0:
            return []
        end = start + len(value)
        points = polygon.tolist() if hasattr(polygon, "tolist") else polygon
        words.append(
            Word(text=value, start=start, end=end, polygon=points, confidence=float(confidence))
        )
        cursor = end
    return words
