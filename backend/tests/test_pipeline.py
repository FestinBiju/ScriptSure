import base64
from io import BytesIO

import pytest
from PIL import Image, ImageDraw, PngImagePlugin

from app.config import Settings
from app.pipeline import InvalidImage, Pipeline, decode_image, join_lines, redact
from app.schemas import Entity, Line, Word


def test_pixels_are_destroyed_and_metadata_is_removed():
    image = Image.new("RGB", (200, 80), "red")
    image.info["patient"] = "Alex Morgan"
    line = Line(
        "Name: Alex Morgan",
        0.99,
        [[10, 10], [190, 10], [190, 40], [10, 40]],
        words=[
            Word("Name:", 0, 5, [[10, 10], [45, 10], [45, 40], [10, 40]]),
            Word("Alex", 6, 10, [[60, 10], [100, 10], [100, 40], [60, 40]]),
            Word("Morgan", 11, 17, [[110, 10], [185, 10], [185, 40], [110, 40]]),
        ],
    )
    join_lines([line])
    entities = [Entity(kind="NAME", text="Alex Morgan", start=6, end=17, source="test")]
    encoded, regions, fallback = redact(image, [line], entities)
    output = Image.open(BytesIO(base64.b64decode(encoded)))
    assert output.getpixel((70, 25)) == (0, 0, 0)
    assert output.getpixel((125, 25)) == (0, 0, 0)
    assert output.getpixel((20, 25)) == (255, 0, 0)
    assert output.info == {}
    assert len(regions) == 2
    assert not fallback


def test_unaligned_words_use_entire_line():
    line = Line("Name: Alex", 0.90, [[10, 10], [180, 10], [180, 40], [10, 40]])
    join_lines([line])
    entity = Entity(kind="NAME", text="Alex", start=6, end=10, source="test")
    encoded, regions, fallback = redact(Image.new("RGB", (200, 80), "white"), [line], [entity])
    assert fallback and regions[0].scope == "line"
    assert Image.open(BytesIO(base64.b64decode(encoded))).getpixel((20, 20)) == (0, 0, 0)


def test_invalid_coordinates_fail_closed():
    line = Line("Alex", 0.90, [[500, 0], [600, 0], [600, 20], [500, 20]])
    join_lines([line])
    with pytest.raises(ValueError):
        redact(
            Image.new("RGB", (200, 80)),
            [line],
            [Entity(kind="NAME", text="Alex", start=0, end=4, source="test")],
        )


def test_alpha_and_exif_are_normalized():
    image = Image.new("RGBA", (20, 10), (255, 0, 0, 0))
    exif = Image.Exif()
    exif[274] = 6
    data = BytesIO()
    metadata = PngImagePlugin.PngInfo()
    metadata.add_text("patient", "Alex Morgan")
    image.save(data, "PNG", exif=exif, pnginfo=metadata)
    clean = decode_image(data.getvalue(), Settings())
    assert clean.size == (10, 20)
    assert clean.getpixel((0, 0)) == (255, 255, 255)
    assert clean.info == {}


@pytest.mark.parametrize("data", [b"", b"not an image", b"<svg></svg>"])
def test_invalid_images(data):
    with pytest.raises(InvalidImage):
        decode_image(data, Settings())


def test_limits():
    with pytest.raises(InvalidImage):
        decode_image(b"a" * 11, Settings(max_file_bytes=10))
    buf = BytesIO()
    Image.new("RGB", (20, 20)).save(buf, "PNG")
    with pytest.raises(InvalidImage):
        decode_image(buf.getvalue(), Settings(max_pixels=100))


def test_handwritten_stroke_outside_ctc_word_box_is_covered():
    # The public prescription's leading date stroke extends left of the OCR
    # word boundary. A transcription-only assertion missed this exposed pixel.
    source = Image.new("RGB", (768, 400), "white")
    ImageDraw.Draw(source).line((536, 194, 551, 220), fill="blue", width=3)
    line = Line(
        "Date: 92105125",
        0.88,
        [[475, 181], [690, 168], [693, 226], [478, 239]],
        words=[
            Word("Date:", 0, 5, [[482, 180], [544, 176], [547, 234], [485, 238]]),
            Word("92105125", 6, 14, [[550, 176], [680, 168], [683, 226], [553, 234]]),
        ],
    )
    join_lines([line])
    entity = Entity(kind="DATE", text="92105125", start=6, end=14, source="field")
    encoded, _, _ = redact(source, [line], [entity])
    output = Image.open(BytesIO(base64.b64decode(encoded)))
    assert output.getpixel((536, 194)) == (0, 0, 0)


def test_padding_does_not_hide_adjacent_clinical_word():
    source = Image.new("RGB", (800, 400), "white")
    draw = ImageDraw.Draw(source)
    draw.rectangle((298, 212, 354, 241), fill="blue")
    draw.rectangle((371, 212, 444, 241), fill="red")
    line = Line(
        "Rao; Plan:",
        0.99,
        [[290, 200], [450, 200], [450, 258], [290, 258]],
        words=[
            Word("Rao;", 0, 4, [[298, 200], [361, 200], [361, 258], [298, 258]]),
            Word("Plan:", 5, 10, [[375, 200], [447, 200], [447, 258], [375, 258]]),
        ],
    )
    join_lines([line])
    entity = Entity(kind="NAME", text="Rao", start=0, end=3, source="field")
    encoded, _, _ = redact(source, [line], [entity])
    output = Image.open(BytesIO(base64.b64decode(encoded)))
    assert output.getpixel((300, 220)) == (0, 0, 0)
    assert (
        output.crop((371, 212, 445, 242)).tobytes() == source.crop((371, 212, 445, 242)).tobytes()
    )


def test_high_ocr_confidence_still_requires_review(detector):
    class ConfidentOCR:
        name = "test"

        def extract(self, image):
            return [Line("Name: Alex Morgan", 0.999, [[0, 0], [199, 0], [199, 30], [0, 30]])]

    data = BytesIO()
    Image.new("RGB", (200, 80), "white").save(data, "PNG")
    result = Pipeline(ConfidentOCR(), detector, Settings()).process(data.getvalue(), "test.png")
    assert result.status == "needs_review"
    assert any("confidence is high" in warning for warning in result.warnings)


def test_transcription_refinement_never_repositions_masks(detector):
    class OCR:
        name = "test"

        def extract(self, image):
            return [Line("Patient: Jahn", 0.7, [[0, 0], [199, 0], [199, 30], [0, 30]])]

    class Refiner:
        def refine(self, image, text, lines, entities):
            from app.refinement import Target, apply_readings
            from app.schemas import HandwritingReview

            entity = entities[0]
            target = Target("NAME", entity.start, entity.end, entity.text, 0.7, [])
            review = HandwritingReview(
                kind="NAME", original=entity.text, reading="Jonathan", applied=True, reason="test"
            )
            revised, rebased = apply_readings(text, entities, [(target, review)])
            return revised, rebased, [review]

    data = BytesIO()
    Image.new("RGB", (200, 80), "blue").save(data, "PNG")
    baseline = Pipeline(OCR(), detector, Settings()).process(data.getvalue(), "test.png")
    enhanced = Pipeline(OCR(), detector, Settings(), Refiner()).process(data.getvalue(), "test.png")
    assert enhanced.extracted_text == "Patient: Jonathan"
    assert enhanced.raw_extracted_text == "Patient: Jahn"
    assert enhanced.masked_text == "Patient: [NAME]"
    assert enhanced.masked_image_base64 == baseline.masked_image_base64
    assert enhanced.regions == baseline.regions


def test_refiner_failure_keeps_original_mask_and_warns(detector):
    class OCR:
        name = "test"

        def extract(self, image):
            return [Line("Patient: Jahn", 0.7, [[0, 0], [199, 0], [199, 30], [0, 30]])]

    class BrokenRefiner:
        def refine(self, *args):
            raise RuntimeError("Simulated inference error")

    data = BytesIO()
    Image.new("RGB", (200, 80), "blue").save(data, "PNG")
    result = Pipeline(OCR(), detector, Settings(), BrokenRefiner()).process(
        data.getvalue(), "test.png"
    )
    assert result.masked_image_base64 and result.extracted_text == "Patient: Jahn"
    assert result.masked_text == "Patient: [NAME]"
    assert any("re-reading was unavailable" in note for note in result.warnings)
