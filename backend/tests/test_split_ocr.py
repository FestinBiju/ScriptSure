import base64
import threading
from io import BytesIO
from types import SimpleNamespace

import numpy as np
import pytest
from PIL import Image, ImageDraw
from rapidocr.ch_ppocr_rec.typings import TextRecOutput

from app.config import Settings
from app.handwriting import HandwritingRecognizer, Reading
from app.layout import field_entities, locate_fields, rectangle
from app.ocr import LocalOCR
from app.pipeline import Pipeline, join_lines
from app.schemas import Line, Word


def line(value, x=10, y=10, width=100, confidence=0.99):
    return Line(value, confidence, rectangle(x, y, x + width, y + 24))


def fields_for(lines):
    text = join_lines(lines)
    return text, locate_fields(text, lines, (600, 400))


class Reader:
    name = "fake TrOCR"

    def __init__(self, readings):
        self.readings = readings
        self.crops = []

    def read(self, crops):
        self.crops = crops
        return self.readings


def process(lines, detector, readings=None):
    class OCR:
        name = "fake PP-OCRv6"

        def extract(self, image):
            return lines

    settings = Settings()
    handwriting = (
        HandwritingRecognizer(settings, Reader(readings)) if readings is not None else None
    )
    image = Image.new("RGB", (600, 400), "white")
    draw = ImageDraw.Draw(image)
    for row in lines:
        x0, y0 = row.polygon[0]
        x1, y1 = row.polygon[2]
        draw.rectangle((x0 + 4, y0 + 4, x1 - 4, y1 - 4), fill="blue")
    data = BytesIO()
    image.save(data, "PNG")
    result = Pipeline(OCR(), detector, settings, handwriting=handwriting).process(
        data.getvalue(), "fictional.png"
    )
    output = Image.open(BytesIO(base64.b64decode(result.masked_image_base64)))
    return result, output


@pytest.mark.parametrize(
    "label,kind",
    [
        ("Name:", "NAME"),
        ("Address:", "GEOGRAPHIC"),
        ("Phone:", "PHONE"),
        ("MRN:", "IDENTIFIER"),
        ("SSN:", "SSN"),
    ],
)
def test_unreadable_detected_value_is_masked_from_label(detector, label, kind):
    result, output = process([line(label), line("", x=150, confidence=0)], detector)
    assert output.getpixel((180, 20)) == (0, 0, 0)
    assert output.getpixel((25, 20)) == (0, 0, 255)
    assert any(r.scope == "field" and r.kind == kind for r in result.regions)
    assert result.unreadable_regions == 1 and result.layout_mask_count == 1


def test_label_masks_possible_field_even_when_detector_misses_value(detector):
    result, output = process([line("Patient name:")], detector)
    assert output.getpixel((180, 20)) == (0, 0, 0)
    assert any(r.source == "layout-inferred" for r in result.regions)


def test_separate_date_label_stops_name_field(detector):
    lines = [
        line("Name:"),
        line("", x=150, width=100, confidence=0),
        line("DOB:", x=290, width=60),
        line("14/03/1987", x=380, width=150),
    ]
    result, output = process(lines, detector)
    assert output.getpixel((180, 20)) == (0, 0, 0)
    assert output.getpixel((420, 20)) == (0, 0, 255)
    assert "14/03/1987" in result.masked_text


def test_inferred_field_stops_before_next_label(detector):
    lines = [line("Name:"), line("Age:", x=300, width=50), line("42", x=390, width=40)]
    _, output = process(lines, detector)
    assert output.getpixel((180, 20)) == (0, 0, 0)
    assert output.getpixel((310, 20)) == (0, 0, 255)
    assert output.getpixel((405, 20)) == (0, 0, 255)


def test_value_directly_below_label_is_sensitive_without_ner():
    text, fields = fields_for([line("Patient name:"), line("Xyzz?", y=48, confidence=0.2)])
    assert [(e.kind, e.text) for e in field_entities(text, fields)] == [("NAME", "Xyzz?")]


def test_layout_does_not_propagate_across_distant_column():
    text, fields = fields_for([line("Name:", width=50), line("Clinical notes", x=520, width=60)])
    assert not field_entities(text, fields)


def test_provider_phone_block_is_excluded(detector):
    lines = [
        line("Doctor: Jane Smith", width=200),
        line("Phone:", y=45),
        line("???", x=150, y=45, confidence=0.1),
        line("Patient name:", y=140),
        line("Xyzz", x=150, y=140, confidence=0.2),
    ]
    result, output = process(lines, detector)
    assert output.getpixel((180, 55)) == (0, 0, 255)
    assert output.getpixel((180, 150)) == (0, 0, 0)
    assert "???" in result.masked_text


def test_unknown_phone_transcription_is_masked_without_digits(detector):
    result, _ = process([line("Phone:"), line("OIl?lO?", x=150, confidence=0.3)], detector)
    assert "OIl?lO?" not in result.masked_text
    assert any(e.kind == "PHONE" for e in result.entities)


def test_layout_preserves_state_only_field():
    text, fields = fields_for([line("Address:"), line("Illinois", x=150)])
    assert not field_entities(text, fields)


def test_handwriting_reading_can_recover_empty_patient_field(detector):
    result, output = process(
        [line("Name:"), line("", x=150, confidence=0)], detector, [Reading("Xyzz", 0.99)]
    )
    assert result.extracted_text == "Name:\nXyzz"
    assert result.raw_extracted_text == "Name:\n"
    assert "Xyzz" not in result.masked_text
    assert any(e.kind == "NAME" and e.text == "Xyzz" for e in result.entities)
    assert output.getpixel((180, 20)) == (0, 0, 0)
    assert result.handwriting_reviews[0].applied


def test_printed_high_confidence_text_does_not_call_handwriting_reader():
    settings = Settings()
    reader = Reader([])
    recognizer = HandwritingRecognizer(settings, reader)
    lines = [line("Name:"), line("Alex Morgan", x=150)]
    text, fields = fields_for(lines)
    revised, _, reviews, _ = recognizer.recognize(
        Image.new("RGB", (600, 400)), text, lines, [], fields
    )
    assert not reader.crops and not reviews
    assert revised == lines


@pytest.mark.parametrize(
    "reading", [Reading("Alex", 0.2), Reading("Alex", 0.99, True), Reading("Alex", float("nan"))]
)
def test_uncertain_or_truncated_handwriting_keeps_original_mask(detector, reading):
    result, output = process(
        [line("Name:"), line("Xyz", x=150, confidence=0.4)], detector, [reading]
    )
    assert "Xyz" in result.extracted_text and "Xyz" not in result.masked_text
    assert not result.handwriting_reviews[0].applied
    assert output.getpixel((180, 20)) == (0, 0, 0)


def test_recognition_failure_keeps_layout_masks(detector):
    result, output = process([line("Name:"), line("", x=150, confidence=0)], detector, [])
    assert output.getpixel((180, 20)) == (0, 0, 0)
    assert any("re-reading was unavailable" in warning for warning in result.warnings)


def test_trOCR_cannot_remove_a_known_name_from_masked_text(detector):
    lines = [line("Patient Alex Morgan reports cough", width=400, confidence=0.5)]
    result, output = process(lines, detector, [Reading("Alex Morgan reports mild cough", 0.99)])
    assert result.handwriting_reviews[0].applied
    assert result.masked_text == "[NAME]"
    assert output.getpixel((25, 20)) == (0, 0, 0)


def test_inline_crop_edit_preserves_date_and_clinical_coordinates(detector):
    value = "Name: Jahn DOB: 14/03/1987"
    row = line(value, width=520, confidence=0.7)
    cursor = 0
    for token, x0, x1 in [
        ("Name:", 10, 80),
        ("Jahn", 110, 180),
        ("DOB:", 240, 300),
        ("14/03/1987", 340, 500),
    ]:
        start = value.index(token, cursor)
        cursor = start + len(token)
        row.words.append(Word(token, start, cursor, rectangle(x0, 10, x1, 34), 0.7))
    result, output = process([row], detector, [Reading("Jonathan", 0.99)])
    assert result.extracted_text == "Name: Jonathan DOB: 14/03/1987"
    assert result.masked_text == "Name: [NAME] DOB: 14/03/1987"
    assert output.getpixel((150, 20)) == (0, 0, 0)
    assert output.getpixel((370, 20)) == (0, 0, 255)


def test_detector_boxes_survive_empty_ppocr_recognition():
    class Engine:
        def __call__(self, image, **kwargs):
            assert kwargs == {"use_det": True, "use_cls": False, "use_rec": False}
            return SimpleNamespace(boxes=np.array([rectangle(10, 10, 90, 30)], np.float32))

        def crop_text_regions(self, image, boxes):
            return [image[10:30, 10:90]]

        def recognize_txt(self, crops):
            return SimpleNamespace(txts=("",), scores=(0.99,), word_results=())

    ocr = LocalOCR.__new__(LocalOCR)
    ocr.engine, ocr._lock = Engine(), threading.Lock()
    ocr._use_cls = False
    rows = ocr.extract(Image.new("RGB", (200, 100)))
    assert len(rows) == 1 and rows[0].text == "" and rows[0].confidence == 0
    assert rows[0].polygon == rectangle(10, 10, 90, 30)


def test_line_limit_is_visible_and_prioritizes_phi_fields():
    settings = Settings(trocr_max_lines=1)
    reader = Reader([Reading("John", 0.99)])
    lines = [
        line("unclear clinical text", y=100, confidence=0.1),
        line("Name:"),
        line("Jahn", x=150, confidence=0.5),
    ]
    text, fields = fields_for(lines)
    revised, _, _, notes = HandwritingRecognizer(settings, reader).recognize(
        Image.new("RGB", (600, 400)), text, lines, [], fields
    )
    assert revised[2].text == "John" and revised[0].text == lines[0].text
    assert any("limit" in note for note in notes)


def test_fluent_unrelated_handwriting_hallucination_is_only_a_suggestion(detector):
    original = "RClo(oldT-irstatPeve"
    result, _ = process(
        [line(original, width=400, confidence=0.6)],
        detector,
        [Reading("HelpLearn to editCommunity portalRecent changesUpload file", 0.99)],
    )
    assert result.extracted_text == original
    assert not result.handwriting_reviews[0].applied


def test_handwriting_cannot_change_a_clinical_dose(detector):
    original = "Amoxicillin 500 mg"
    result, _ = process(
        [line(original, width=400, confidence=0.6)], detector, [Reading("Amoxicillin 800 mg", 0.99)]
    )
    assert result.extracted_text == original
    assert not result.handwriting_reviews[0].applied


def test_supported_clinical_spelling_can_use_trOCR_without_masking_it(detector):
    result, output = process(
        [line("Ampxicillin 500 mg", width=400, confidence=0.6)],
        detector,
        [Reading("Amoxicillin 500 mg", 0.99)],
    )
    assert result.extracted_text == "Amoxicillin 500 mg"
    assert result.masked_text == result.extracted_text
    assert result.handwriting_reviews[0].applied
    assert output.getpixel((25, 20)) == (0, 0, 255)


def test_layout_field_does_not_reintroduce_a_date_as_name():
    text, fields = fields_for([line("Name: Alex 14/03/1987", width=400)])
    assert [(e.kind, e.text) for e in field_entities(text, fields)] == [("NAME", "Alex")]


def test_patient_prefixed_phone_label_works_without_any_readable_value(detector):
    result, output = process([line("Patient phone:"), line("", x=150, confidence=0)], detector)
    assert output.getpixel((180, 20)) == (0, 0, 0)
    assert any(r.kind == "PHONE" and r.scope == "field" for r in result.regions)


def test_multiline_address_stays_in_its_column_and_preserves_state():
    text, fields = fields_for(
        [
            line("Address:"),
            line("Unknown Street", x=150),
            line("Unknown City", x=150, y=48),
            line("Illinois", x=150, y=86),
            line("Diagnosis: cough", x=150, y=124, width=250),
        ]
    )
    assert [(e.kind, e.text) for e in field_entities(text, fields)] == [
        ("GEOGRAPHIC", "Unknown Street"),
        ("GEOGRAPHIC", "Unknown City"),
    ]


def test_empty_word_row_cannot_shift_the_next_lines_coordinates():
    boxes = np.array([rectangle(10, 10, 90, 30), rectangle(150, 10, 230, 30)], np.float32)

    class Engine:
        def __call__(self, image, **kwargs):
            return SimpleNamespace(boxes=boxes)

        def crop_text_regions(self, image, boxes):
            return [image[10:30, 10:90], image[10:30, 150:230]]

        def recognize_txt(self, crops):
            return TextRecOutput(
                txts=("", "Alex"), scores=[0.0, 0.9], word_results=((), (("Alex", 0.9, None),))
            )

        def calc_word_boxes(self, crops, mapped_boxes, row):
            assert row.txts == ("Alex",)
            assert np.array_equal(mapped_boxes[0], boxes[1])
            return ((("Alex", 0.9, boxes[1]),),)

    ocr = LocalOCR.__new__(LocalOCR)
    ocr.engine, ocr._lock, ocr._use_cls = Engine(), threading.Lock(), False
    rows = ocr.extract(Image.new("RGB", (300, 100)))
    assert len(rows) == 2 and not rows[0].words
    assert rows[1].words[0].polygon == rectangle(150, 10, 230, 30)
