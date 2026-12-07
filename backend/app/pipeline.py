import base64
import math
import time
import warnings
from io import BytesIO
from uuid import uuid4

from PIL import Image, ImageChops, ImageOps, UnidentifiedImageError

from .config import Settings
from .mask_edges import preserve_neighbouring_ink
from .phi import PhiDetector, masked_text
from .schemas import DocumentResult, Entity, Line, Region


class InvalidImage(ValueError):
    pass


def decode_image(data: bytes, settings: Settings) -> Image.Image:
    if len(data) > settings.max_file_bytes:
        raise InvalidImage("Image exceeds the 15 MB limit.")
    try:
        with warnings.catch_warnings():
            warnings.simplefilter("error", Image.DecompressionBombWarning)
            with Image.open(BytesIO(data)) as source:
                if source.format not in {"JPEG", "PNG", "WEBP"}:
                    raise InvalidImage("Use a PNG, JPEG, or WebP image.")
                if getattr(source, "n_frames", 1) != 1:
                    raise InvalidImage("Animated images are not supported. Upload a still image.")
                if source.width * source.height > settings.max_pixels:
                    raise InvalidImage("Image exceeds the 24 megapixel limit.")
                source.load()
                oriented = ImageOps.exif_transpose(source)
                rgba = oriented.convert("RGBA")
                # Flatten transparency so hidden RGB data cannot survive an export.
                clean = Image.new("RGB", oriented.size, "white")
                clean.paste(rgba, mask=rgba.getchannel("A"))
                return clean
    except InvalidImage:
        raise
    except (
        UnidentifiedImageError,
        OSError,
        ValueError,
        Image.DecompressionBombError,
        Image.DecompressionBombWarning,
    ) as exc:
        raise InvalidImage("This image is invalid or cannot be decoded.") from exc


def join_lines(lines: list[Line]) -> str:
    cursor = 0
    for line in lines:
        line.start = cursor
        line.end = cursor + len(line.text)
        cursor = line.end + 1
    return "\n".join(line.text for line in lines)


def padded_box(polygon: list[list[float]], size: tuple[int, int]) -> list[int]:
    if len(polygon) != 4 or any(len(point) != 2 for point in polygon):
        raise ValueError("Invalid OCR coordinates")
    if not all(math.isfinite(value) for point in polygon for value in point):
        raise ValueError("Invalid OCR coordinates")
    xs, ys = [p[0] for p in polygon], [p[1] for p in polygon]
    if max(xs) <= min(xs) or max(ys) <= min(ys):
        raise ValueError("Empty OCR region")
    width, height = size
    if min(xs) >= width or min(ys) >= height or max(xs) < 0 or max(ys) < 0:
        raise ValueError("OCR coordinates outside image")
    height_pixels = max(ys) - min(ys)
    # CTC word boundaries can undercut leading/trailing handwriting strokes.
    # More horizontal padding covers those strokes; neighbours below constrain it.
    margin_x = max(3, math.ceil(height_pixels * 0.25))
    margin_y = max(3, math.ceil(height_pixels * 0.12))
    return [
        max(0, math.floor(min(xs)) - margin_x),
        max(0, math.floor(min(ys)) - margin_y),
        min(width - 1, math.ceil(max(xs)) + margin_x),
        min(height - 1, math.ceil(max(ys)) + margin_y),
    ]


def protect_adjacent_words(box, polygon, line, start, end):
    """Limit added horizontal padding at non-PHI word boundaries on this line.

    Never shrink the OCR region itself. Demographic labels may have an inaccurate
    boundary with their value, so a colon-ended label is allowed to lose pixels.
    """
    left, right = min(p[0] for p in polygon), max(p[0] for p in polygon)
    for word in line.words:
        if word.end <= start and word.text.rstrip().endswith((":", "=")):
            continue
        word_left = min(p[0] for p in word.polygon)
        word_right = max(p[0] for p in word.polygon)
        if word.end <= start and word_right <= left:
            box[0] = max(box[0], min(math.floor(left), math.ceil(word_right) + 1))
        elif word.start >= end and word_left >= right:
            # A following word's CTC start can sit inside its first glyph.
            # Leave most of the estimated gap free on the trailing edge.
            boundary = right + (word_left - right) * 0.25
            box[2] = min(box[2], max(math.ceil(right), math.floor(boundary)))
    return box


def redact(image: Image.Image, lines: list[Line], entities: list[Entity], *, trace=None):
    mask = Image.new("L", image.size, 0)
    regions: list[Region] = []
    fallback = False
    seen = set()
    for entity in entities:
        matched_line = False
        for line in lines:
            if entity.start >= line.end or entity.end <= line.start:
                continue
            matched_line = True
            start = max(entity.start - line.start, 0)
            end = min(entity.end - line.start, len(line.text))
            words = [word for word in line.words if word.start < end and word.end > start]
            covered = {
                position
                for word in words
                for position in range(max(start, word.start), min(end, word.end))
            }
            required = {p for p in range(start, end) if not line.text[p].isspace()}
            if required and words and required <= covered:
                polygons = [word.polygon for word in words]
                scope = "word"
            else:
                # Never estimate character widths for redaction. A wider opaque
                # mask is safer when OCR cannot align a sensitive span exactly.
                polygons, scope, fallback = [line.polygon], "line", True
            for polygon in polygons:
                box = padded_box(polygon, image.size)
                if scope == "word":
                    box = protect_adjacent_words(box, polygon, line, start, end)
                key = tuple(box)
                if key not in seen:
                    extent = (box[0], box[1], box[2] + 1, box[3] + 1)
                    word_mask = Image.new("L", (extent[2] - extent[0], extent[3] - extent[1]), 255)
                    if scope == "word":
                        preserve_neighbouring_ink(
                            image, word_mask, box, polygon, line, lines, entities
                        )
                    # Union opaque masks so preserving a neighbouring stroke
                    # can never undo a previously redacted identifier.
                    combined = ImageChops.lighter(mask.crop(extent), word_mask)
                    mask.paste(combined, (box[0], box[1]))
                    regions.append(Region(kind=entity.kind, box=box, scope=scope))
                    seen.add(key)
        if not matched_line:
            raise ValueError("A detected PHI span could not be located in the image")
    result = image.copy()
    if trace is not None:
        trace["mask_bitmap"] = mask.copy()
    result.paste((0, 0, 0), mask=mask)
    # Construct a fresh RGB bitmap, with no EXIF, text chunks, or original file data.
    clean = Image.frombytes("RGB", result.size, result.tobytes())
    output = BytesIO()
    clean.save(output, format="PNG")
    return base64.b64encode(output.getvalue()).decode("ascii"), regions, fallback


class Pipeline:
    def __init__(self, ocr, detector: PhiDetector, settings: Settings, refiner=None):
        self.ocr, self.detector, self.settings = ocr, detector, settings
        self.refiner = refiner
        self.name = ocr.name + (" + name/date crop ensemble" if refiner is not None else "")

    def process(self, data: bytes, filename: str, *, trace=None) -> DocumentResult:
        start = time.perf_counter()
        image = decode_image(data, self.settings)
        lines = self.ocr.extract(image)
        text = join_lines(lines)
        entities = self.detector.analyze(text, lines=lines) if text.strip() else []
        encoded, regions, fallback = redact(image, lines, entities, trace=trace)
        raw_text = text
        reviews = []
        refinement_failed = False
        if self.refiner is not None:
            try:
                text, entities, reviews = self.refiner.refine(image, text, lines, entities)
            except Exception:
                # Keep original transcription and already-rendered masks. An
                # optional second pass must never reveal pixels or fail an image.
                refinement_failed = True
        low_confidence = sum(line.confidence < self.settings.review_confidence for line in lines)
        # Recognition confidence is not a de-identification guarantee: the
        # handwriting evaluation found incorrect high-confidence transcriptions.
        notes = (
            [
                "Review automatic masks before sharing. OCR can miss handwriting even "
                "when its confidence is high."
            ]
            if lines
            else []
        )
        if not lines:
            notes.append(
                "No readable text was found. The image is unchanged; "
                "add masks manually or upload a clearer image."
            )
        elif not entities:
            notes.append("No PHI was detected. Check the image before sharing.")
        if low_confidence:
            notes.append(
                f"{low_confidence} text region(s) were difficult to read. "
                "Check handwriting and faint text."
            )
        if fallback:
            notes.append(
                "Some masks cover a full text line because exact word positions were unavailable."
            )
        if reviews:
            notes.append("Check the suggested name/date readings against the image.")
        if refinement_failed:
            notes.append(
                "Handwriting re-reading was unavailable for this image; the original OCR was kept."
            )
        return DocumentResult(
            id=uuid4().hex,
            filename=filename,
            status="needs_review" if notes else "completed",
            extracted_text=text,
            raw_extracted_text=raw_text,
            handwriting_reviews=reviews,
            masked_text=masked_text(text, entities),
            entities=entities,
            regions=regions,
            masked_image_base64=encoded,
            width=image.width,
            height=image.height,
            processing_ms=round((time.perf_counter() - start) * 1000),
            low_confidence_lines=low_confidence,
            warnings=notes,
        )


def load_pipeline(settings: Settings) -> Pipeline:
    from .ocr import LocalOCR

    if settings.pipeline_mode != "legacy":
        from .vlm.pipeline import VLMPipeline
        from .vlm.runtime import OllamaClient

        client = OllamaClient(settings)
        ocr = None
        if settings.pipeline_mode == "vlm-grounded":
            required = [
                f"PP-OCRv6_det_{settings.model_size}.onnx",
                f"PP-OCRv6_rec_{settings.model_size}.onnx",
                "ch_ppocr_mobile_v2.0_cls_mobile.onnx",
            ]
            # Provisioning is separate: do not download OCR weights during private inference.
            if all((settings.model_dir / name).is_file() for name in required):
                try:
                    ocr = LocalOCR(settings)
                except Exception:
                    pass  # The image-based VLM path remains available.
        return VLMPipeline(settings, client, ocr)

    from .refinement import HandwritingRefiner

    ocr = LocalOCR(settings)
    refiner = HandwritingRefiner(ocr, settings) if settings.refine_handwriting else None
    return Pipeline(ocr, PhiDetector(), settings, refiner)
