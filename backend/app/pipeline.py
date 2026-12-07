import base64
import math
import time
import warnings
from io import BytesIO
from uuid import uuid4

from PIL import Image, ImageChops, ImageOps, UnidentifiedImageError

from .config import Settings
from .layout import bounds, field_entities, locate_fields
from .mask_edges import preserve_neighbouring_ink
from .phi import PhiDetector, masked_text, merge_entities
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


def redact(
    image: Image.Image,
    lines: list[Line],
    entities: list[Entity],
    field_regions: list[Region] | None = None,
    baseline=None,
):
    mask = Image.new("L", image.size, 0)
    regions: list[Region] = []
    seen = set()
    # Both readers contribute masks. A new transcription can add a sensitive
    # area but can never remove one found by the first reader or layout pass.
    plans = [(lines, entities)] + ([baseline] if baseline is not None else [])
    for plan_lines, plan_entities in plans:
        add_entity_masks(image, mask, regions, seen, plan_lines, plan_entities)
    fallback = any(region.scope == "line" for region in regions)
    for region in field_regions or []:
        key = tuple(region.box)
        x0, y0, x1, y1 = region.box
        mask.paste(255, (x0, y0, x1 + 1, y1 + 1))
        if key not in seen:
            regions.append(region)
            seen.add(key)
        else:
            for existing in regions:
                if tuple(existing.box) == key:
                    existing.scope, existing.source = "field", region.source
    result = image.copy()
    result.paste((0, 0, 0), mask=mask)
    # Construct a fresh RGB bitmap, with no EXIF, text chunks, or original file data.
    clean = Image.frombytes("RGB", result.size, result.tobytes())
    output = BytesIO()
    clean.save(output, format="PNG")
    return base64.b64encode(output.getvalue()).decode("ascii"), regions, fallback


def add_entity_masks(image, mask, regions, seen, lines, entities):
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
                polygons, scope = [line.polygon], "line"
            for polygon in polygons:
                box = padded_box(polygon, image.size)
                if scope == "word":
                    box = protect_adjacent_words(box, polygon, line, start, end)
                key = tuple(box)
                extent = (box[0], box[1], box[2] + 1, box[3] + 1)
                word_mask = Image.new("L", (extent[2] - extent[0], extent[3] - extent[1]), 255)
                if scope == "word":
                    preserve_neighbouring_ink(image, word_mask, box, polygon, line, lines, entities)
                # Even equal bounding boxes can contain different notches.
                # Union the actual masks from both plans before deduplicating
                # metadata, so one plan's clinical preservation cannot expose
                # ink the other plan identified as sensitive.
                combined = ImageChops.lighter(mask.crop(extent), word_mask)
                mask.paste(combined, (box[0], box[1]))
                if key not in seen:
                    regions.append(Region(kind=entity.kind, box=box, scope=scope))
                    seen.add(key)
        if not matched_line:
            raise ValueError("A detected PHI span could not be located in the image")


class Pipeline:
    def __init__(
        self, ocr, detector: PhiDetector, settings: Settings, refiner=None, handwriting=None
    ):
        self.ocr, self.detector, self.settings = ocr, detector, settings
        self.refiner = refiner
        self.handwriting = handwriting
        self.name = ocr.name + (" + name/date crop ensemble" if refiner is not None else "")
        if handwriting is not None:
            self.name += f" + {handwriting.name}"
        self.name += " + field layout"
        if settings.pipeline_mode == "beta":
            self.name += " + beta page recovery"

    def process(self, data: bytes, filename: str, *, trace=None) -> DocumentResult:
        start = time.perf_counter()
        image = decode_image(data, self.settings)
        lines = self.ocr.extract(image)
        text = join_lines(lines)
        fields = locate_fields(text, lines, image.size)
        entities = merge_entities(
            (self.detector.analyze(text, lines=lines) if text.strip() else [])
            + field_entities(text, fields),
            text,
        )
        raw_text = text
        reviews = []
        refinement_failed = False
        handwriting_notes = []
        raw_lines, raw_entities = lines, entities
        unreadable = sum(not line.text.strip() for line in lines)
        field_regions = []
        page_evidence = None
        for area in fields:
            if not area.polygon or (area.start < area.end and not area.inferred):
                continue
            box = padded_box(area.polygon, image.size)
            if area.inferred:
                x0, y0, x1, y1 = bounds(area.polygon)
                box = [
                    max(0, math.floor(x0)),
                    max(0, math.floor(y0)),
                    min(image.width - 1, math.ceil(x1)),
                    min(image.height - 1, math.ceil(y1)),
                ]
            field_regions.append(
                Region(
                    kind=area.kind,
                    box=box,
                    scope="field",
                    source="layout-inferred" if area.inferred else "layout-field",
                )
            )
        if self.settings.pipeline_mode == "beta":
            from .detection import recover_page
            from .document_structure import carry_sensitive_text, check_name_anchors, extend_fields
            from .segmentation import reconstruct_page

            baseline_fields = fields
            baseline_region_count = len(field_regions)
            try:
                page_evidence = recover_page(image, raw_lines, self.ocr, self.settings, fields)
                hypotheses = reconstruct_page(
                    image, page_evidence, self.ocr, self.settings.beta_max_regions
                )
                lines = page_evidence.lines
                text = join_lines(lines)
                fields = locate_fields(text, lines, image.size)
                fields, relations, role_reviews = extend_fields(
                    text, lines, fields, self.detector, image.size
                )
                page_evidence.review.extend(role_reviews)
                entities = merge_entities(
                    self.detector.analyze(text, lines=lines)
                    + field_entities(text, fields)
                    + carry_sensitive_text(raw_lines, raw_entities, lines),
                    text,
                )
                entities, anchor_reviews = check_name_anchors(entities, lines, image.size)
                entities = merge_entities(
                    entities + carry_sensitive_text(raw_lines, raw_entities, lines), text
                )
                page_evidence.review.extend(anchor_reviews)
                for area in fields:
                    if area.polygon and area.start == area.end:
                        box = padded_box(area.polygon, image.size)
                        if area.inferred:
                            x0, y0, x1, y1 = bounds(area.polygon)
                            box = [
                                max(0, math.floor(x0)),
                                max(0, math.floor(y0)),
                                min(image.width - 1, math.ceil(x1)),
                                min(image.height - 1, math.ceil(y1)),
                            ]
                        field_regions.append(
                            Region(
                                kind=area.kind,
                                box=box,
                                scope="field",
                                source="layout-inferred" if area.inferred else "layout-field",
                            )
                        )
                if trace is not None:
                    trace["hypotheses"] = hypotheses
                    trace["relations"] = relations
            except Exception as exc:
                from .detection import PageEvidence
                from .schemas import ReviewRegion

                lines, text, entities, fields = raw_lines, raw_text, raw_entities, baseline_fields
                field_regions = field_regions[:baseline_region_count]
                page_evidence = PageEvidence(lines, raw_lines)
                page_evidence.review.append(
                    ReviewRegion(
                        region_id="page-recovery-failed",
                        box=[0, 0, image.width - 1, image.height - 1],
                        stage="detection",
                        reason="Page recovery was unavailable; check for missed writing.",
                    )
                )
                if trace is not None:
                    trace["recovery_error_type"] = type(exc).__name__
        if self.handwriting is not None:
            try:
                revised, carried, reviews, handwriting_notes = self.handwriting.recognize(
                    image, text, lines, entities, fields
                )
                revised_text = join_lines(revised)
                revised_fields = locate_fields(revised_text, revised, image.size)
                if self.settings.pipeline_mode == "beta":
                    from .document_structure import extend_fields

                    revised_fields, _, _ = extend_fields(
                        revised_text, revised, revised_fields, self.detector, image.size
                    )
                revised_entities = merge_entities(
                    carried
                    + self.detector.analyze(revised_text, lines=revised)
                    + field_entities(revised_text, revised_fields),
                    revised_text,
                )
                if page_evidence is not None:
                    from .document_structure import check_name_anchors

                    revised_entities, anchor_reviews = check_name_anchors(
                        revised_entities, revised, image.size
                    )
                    revised_entities = merge_entities(revised_entities + carried, revised_text)
                    page_evidence.review.extend(anchor_reviews)
                lines, text, entities = revised, revised_text, revised_entities
            except Exception:
                # Detection/layout masks still work if optional recognition fails.
                refinement_failed = True
        encoded, regions, fallback = redact(
            image, lines, entities, field_regions, baseline=(raw_lines, raw_entities)
        )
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
        elif not entities and not field_regions:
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
            notes.append("Check the suggested handwriting readings against the image.")
        if unreadable:
            notes.append(
                f"{unreadable} detected text region(s) had no PP-OCRv6 reading. "
                "Label-associated fields were masked using their layout."
            )
        if field_regions:
            notes.append(
                "Some masks cover possible PHI fields inferred from printed labels. "
                "Check their boundaries and add any missing masks."
            )
        notes.extend(handwriting_notes)
        if refinement_failed:
            notes.append(
                "Handwriting re-reading was unavailable for this image; the original OCR was kept."
            )
        if page_evidence is not None:
            from .schemas import ReviewRegion

            for review in reviews:
                if review.box is not None:
                    page_evidence.review.append(
                        ReviewRegion(
                            region_id=review.region_id,
                            box=review.box,
                            stage="recognition",
                            reason=review.reason,
                        )
                    )
            for index, region in enumerate(regions):
                if region.scope == "line":
                    page_evidence.review.append(
                        ReviewRegion(
                            region_id=f"broad-mask-{index}",
                            box=region.box,
                            stage="mask",
                            reason="This mask covers a full line; check nearby clinical text.",
                        )
                    )
            unique_reviews = {}
            for item in page_evidence.review:
                unique_reviews.setdefault((tuple(item.box), item.stage, item.reason), item)
            page_evidence.review = list(unique_reviews.values())
            if page_evidence.review:
                notes.append(
                    "Some page areas need a closer check for missed or overlapping writing."
                )
            if page_evidence.coverage.budget_exhausted:
                notes.append("The page recovery budget was reached; some areas remain unresolved.")
            page_evidence.coverage.unresolved_regions = len(page_evidence.review)
        if trace is not None:
            trace.update({"lines": lines, "original_lines": raw_lines, "entities": entities})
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
            unreadable_regions=unreadable,
            layout_mask_count=len(field_regions),
            review_regions=page_evidence.review if page_evidence else [],
            coverage=page_evidence.coverage if page_evidence else None,
            warnings=notes,
        )


def load_pipeline(settings: Settings) -> Pipeline:
    from .handwriting import HandwritingRecognizer
    from .ocr import LocalOCR

    ocr = LocalOCR(settings)
    handwriting = HandwritingRecognizer(settings) if settings.refine_handwriting else None
    return Pipeline(ocr, PhiDetector(), settings, handwriting=handwriting)
