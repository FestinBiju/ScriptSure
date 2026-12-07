import base64
from io import BytesIO

import numpy as np
import pytest
from PIL import Image, ImageDraw

from app.config import Settings
from app.detection import PageEvidence, recover_page, same_line_coverage, tile_boxes, uncovered_ink
from app.layout import rectangle
from app.pipeline import Pipeline
from app.schemas import Line
from app.segmentation import join_fragments, reconstruct_page, split_lines


def line(text, box, **kwargs):
    return Line(text, 0.9, rectangle(*box), **kwargs)


def test_tile_plan_has_overlap_and_covers_every_edge():
    coverage = np.zeros((180, 230), dtype=np.int32)
    boxes = tile_boxes((230, 180), 100, 20)
    for x0, y0, x1, y1 in boxes:
        coverage[y0:y1, x0:x1] += 1
    assert coverage.min() == 1 and coverage.max() > 1
    assert not tile_boxes((100, 80), 100, 20)


def test_tile_detection_maps_back_to_source_and_deduplicates():
    class OCR:
        def detect_regions(self, image):
            return [rectangle(10, 10, 50, 30)]

        def recognize_regions(self, image, polygons):
            return [Line("", 0, polygon) for polygon in polygons]

    image = Image.new("RGB", (200, 80), "white")
    baseline = [line("original", (10, 10, 50, 30))]
    result = recover_page(
        image,
        baseline,
        OCR(),
        Settings(beta_tile_size=100, beta_tile_overlap=20, beta_max_retries=0),
    )
    assert len(result.lines) == 3
    assert result.lines[1].polygon[0] == [90, 10]
    assert result.lines[2].polygon[0] == [110, 10]
    assert result.baseline == baseline
    assert result.coverage.tiles_processed == 3


def test_budget_exhaustion_reports_unprocessed_page_areas():
    class OCR:
        def detect_regions(self, image):
            return []

    evidence = recover_page(
        Image.new("RGB", (300, 180), "white"),
        [],
        OCR(),
        Settings(beta_tile_size=100, beta_tile_overlap=20, beta_max_tiles=1),
    )
    assert evidence.coverage.budget_exhausted
    assert evidence.coverage.tiles_processed == 1
    assert len(evidence.review) == evidence.coverage.tiles_planned - 1


def test_nested_field_label_is_not_reintroduced_as_a_separate_row():
    assert same_line_coverage(rectangle(10, 10, 50, 30), rectangle(10, 10, 180, 30))
    assert not same_line_coverage(rectangle(10, 10, 50, 30), rectangle(10, 10, 180, 90))


def test_recognition_failure_retains_detected_geometry():
    class OCR:
        def detect_regions(self, image):
            return [rectangle(10, 10, 40, 30)]

        def recognize_regions(self, image, polygons):
            raise RuntimeError("reader failed")

    evidence = recover_page(
        Image.new("RGB", (120, 80), "white"),
        [],
        OCR(),
        Settings(beta_tile_size=100, beta_tile_overlap=20),
    )
    assert evidence.lines and all(row.text == "" for row in evidence.lines)
    assert any("could not be transcribed" in item.reason for item in evidence.review)


def writing_image():
    image = Image.new("RGB", (200, 120), "white")
    draw = ImageDraw.Draw(image)
    for y in (25, 65):
        for x in range(25, 120, 10):
            draw.rectangle((x, y, x + 4, y + 13), fill=(30, 40, 80))
    return image


def test_two_ink_lines_are_split_and_keep_all_source_ink():
    image = writing_image()
    parts = split_lines(image, rectangle(20, 20, 130, 85))
    assert len(parts) == 2
    from app.evaluation import raster

    coverage = raster(image.size, parts)
    ink = np.asarray(image.convert("L")) < 170
    assert np.all(coverage[ink])
    assert max(p[1] for p in parts[0]) < min(p[1] for p in parts[1]) + 1


def test_split_recognition_failure_keeps_both_unreadable_lines():
    class OCR:
        def recognize_regions(self, image, polygons):
            raise RuntimeError("reader failed")

    original = line("merged", (20, 20, 130, 85), region_id="one")
    evidence = PageEvidence([original], [original])
    hypotheses = reconstruct_page(writing_image(), evidence, OCR(), 10)
    assert len(evidence.lines) == len(hypotheses) == 2
    assert all(row.text == "" and row.provenance == "split" for row in evidence.lines)
    assert evidence.baseline == [original]


def test_fragments_join_without_inventing_word_positions_or_crossing_labels():
    left = line("Alex", (10, 10, 50, 30))
    right = line("Morgan", (60, 12, 115, 32))
    joined = join_fragments([right, left])
    assert len(joined) == 1 and joined[0].text == "Alex Morgan"
    assert [w.polygon for w in joined[0].words] == [left.polygon, right.polygon]
    assert joined[0].words[1].start == 5
    label = line("DOB:", (120, 12, 150, 32))
    assert len(join_fragments([left, right, label])) == 2


def test_residual_ink_is_a_review_proposal_not_phi():
    image = writing_image()
    proposals, _ = uncovered_ink(image, [])
    assert len(proposals) >= 1
    covered, _ = uncovered_ink(image, [line("", (15, 15, 140, 90))])
    assert not covered


def test_beta_keeps_baseline_mask_when_recovery_fails(detector):
    class OCR:
        name = "test"

        def extract(self, image):
            return [line("Patient name: Alex Morgan", (10, 10, 180, 30))]

        def detect_regions(self, image):
            raise RuntimeError("detector failed")

    image = Image.new("RGB", (250, 100), "white")
    ImageDraw.Draw(image).rectangle((20, 15, 170, 25), fill="blue")
    data = BytesIO()
    image.save(data, "PNG")
    pipeline = Pipeline(
        OCR(), detector, Settings(pipeline_mode="beta", beta_tile_size=100, beta_tile_overlap=20)
    )
    result = pipeline.process(data.getvalue(), "fictional.png")
    output = Image.open(BytesIO(base64.b64decode(result.masked_image_base64)))
    assert output.getpixel((120, 20)) == (0, 0, 0)
    assert result.review_regions and result.status == "needs_review"
    assert result.coverage.tiles_processed == 0
    assert result.coverage.tiles_failed == result.coverage.tiles_planned


def test_invalid_geometry_does_not_abort_other_recovery(detector):
    invalid = [[10, 10], [50, 10], [10, 30], [50, 30]]

    class OCR:
        name = "test"

        def extract(self, image):
            return [Line("Patient name: Alex Morgan", 0.9, invalid)]

        def detect_regions(self, image):
            return [invalid, rectangle(65, 50, 95, 70)]

        def recognize_regions(self, image, polygons):
            return [Line("Pulse: 80", 0.9, polygon) for polygon in polygons]

    image = Image.new("RGB", (200, 100), "white")
    ImageDraw.Draw(image).rectangle((20, 15, 45, 25), fill="blue")
    data = BytesIO()
    image.save(data, "PNG")
    trace = {}
    result = Pipeline(
        OCR(), detector, Settings(pipeline_mode="beta", beta_tile_size=100, beta_tile_overlap=20)
    ).process(data.getvalue(), "fictional.png", trace=trace)
    assert "recovery_error_type" not in trace
    assert "Pulse: 80" in result.extracted_text
    assert "Alex Morgan" not in result.masked_text
    assert any("boundaries" in item.reason for item in result.review_regions)
    assert any(item.stage == "segmentation" for item in result.review_regions)
    output = Image.open(BytesIO(base64.b64decode(result.masked_image_base64)))
    assert output.getpixel((30, 20)) == (0, 0, 0)


def test_beta_inferred_field_keeps_neighboring_date_pixels(detector):
    class OCR:
        name = "test"

        def extract(self, image):
            return [
                line("Name:", (10, 10, 55, 30)),
                line("DOB: 01/02/2000", (180, 10, 320, 30)),
            ]

        def detect_regions(self, image):
            return []

    image = Image.new("RGB", (350, 100), "white")
    draw = ImageDraw.Draw(image)
    draw.rectangle((75, 15, 130, 25), fill="blue")
    draw.rectangle((180, 15, 310, 25), fill="green")
    data = BytesIO()
    image.save(data, "PNG")
    outputs = [
        Pipeline(OCR(), detector, Settings(pipeline_mode=mode)).process(
            data.getvalue(), "fictional.png"
        )
        for mode in ("legacy", "beta")
    ]
    arrays = [
        np.asarray(Image.open(BytesIO(base64.b64decode(result.masked_image_base64))))
        for result in outputs
    ]
    assert np.array_equal(arrays[0], arrays[1])
    assert tuple(arrays[1][20, 180]) == (0, 128, 0)


def test_invalid_pipeline_or_budgets_fail_at_configuration():
    with pytest.raises(ValueError):
        Settings(pipeline_mode="unknown")
    with pytest.raises(ValueError):
        Settings(beta_tile_overlap=2000)


def test_beta_api_exposes_review_geometry_and_keeps_flattened_output(detector):
    from fastapi.testclient import TestClient

    from app.main import create_app

    class OCR:
        name = "test"

        def extract(self, image):
            return [line("Patient name: Alex Morgan", (10, 10, 180, 30))]

        def detect_regions(self, image):
            return []

    image = Image.new("RGB", (250, 100), "white")
    ImageDraw.Draw(image).rectangle((20, 15, 170, 25), fill="blue")
    data = BytesIO()
    image.save(data, "PNG")
    settings = Settings(pipeline_mode="beta")
    with TestClient(create_app(Pipeline(OCR(), detector, settings), settings)) as client:
        response = client.post("/api/process", files={"files": ("fictional.png", data.getvalue())})
    assert response.status_code == 200
    document = response.json()["documents"][0]
    assert document["coverage"] is not None and document["review_regions"]
    output = Image.open(BytesIO(base64.b64decode(document["masked_image_base64"])))
    assert output.mode == "RGB" and output.getpixel((120, 20)) == (0, 0, 0)
    assert not output.info
