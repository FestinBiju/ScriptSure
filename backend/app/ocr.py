import threading
from typing import Any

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
        # Force lazy model loading before readiness is reported.
        warmup = Image.new("RGB", (512, 96), "white")
        ImageDraw.Draw(warmup).text(
            (12, 24),
            "Model warmup 0123456789",
            fill="black",
            font=ImageFont.load_default(size=24),
        )
        self.engine(warmup)

    def extract(self, image: Image.Image) -> list[Line]:
        with self._lock:
            output = self.engine(image)
        if output.txts is None:
            return []
        all_words = output.word_results or ()
        lines: list[Line] = []
        for index, (text, score, box) in enumerate(
            zip(output.txts, output.scores, output.boxes, strict=True)
        ):
            # Some OCR versions omit empty word rows. Only accept unambiguous alignment.
            word_row = all_words[index] if len(all_words) == len(output.txts) else ()
            lines.append(
                Line(
                    text=text,
                    confidence=float(score),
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
