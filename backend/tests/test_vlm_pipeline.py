import base64
from io import BytesIO

import numpy as np
import pytest
from fastapi.testclient import TestClient
from PIL import Image, ImageDraw
from pydantic import ValidationError

from app.config import Settings
from app.main import create_app
from app.schemas import Line, Word
from app.vlm.contracts import Audit, Candidate, PageReading, Scan, Verification, policy_action
from app.vlm.grounding import complete_edge_strokes, ocr_polygons
from app.vlm.mask_plan import render_masks
from app.vlm.pipeline import VLMPipeline
from app.vlm.proposals import Proposal, add_proposals
from app.vlm.runtime import VLMError
from app.vlm.views import plan_views, rectangle, view_for


def candidate(**changes):
    return Candidate(
        **(
            {
                "text": "Alex Morgan",
                "kind": "NAME",
                "role": "patient",
                "action": "mask",
                "evidence": "patient_label",
                "box": [125, 250, 400, 375],
            }
            | changes
        )
    )


def fixture_image():
    image = Image.new("RGB", (400, 160), "white")
    draw = ImageDraw.Draw(image)
    draw.rectangle((55, 44, 155, 56), fill="blue")
    draw.rectangle((220, 44, 350, 56), fill="green")
    data = BytesIO()
    image.save(data, "PNG")
    return image, data.getvalue()


class Reader:
    model = "fictional-local-reader"
    digest = "a" * 64
    version = "fixture"
    lock = {}

    def verify(self):
        if self.failure == "readiness":
            raise VLMError("runtime unavailable")

    def __init__(self, regions=None, *, failure=None, changed_text=False):
        self.regions = regions if regions is not None else [candidate()]
        self.failure, self.changed_text = failure, changed_text
        self.calls = []

    def infer(self, images, prompt, schema, budget):
        budget.reserve(images)
        self.calls.append(schema)
        if schema is self.failure:
            raise VLMError("local reader failure")
        if schema is Scan:
            return Scan(complete=True, regions=self.regions)
        if schema is PageReading:
            return PageReading(text="Fictional patient name: Alex Morgan", complete=True)
        if schema is Audit:
            return Audit(complete=True, remaining=[], overmasked=[])
        return Verification(
            box=[195, 333, 625, 667],
            boundary="value_only",
            text="Alec Morgan" if self.changed_text else "Alex Morgan",
        )


class OCR:
    def extract(self, image):
        return [
            Line(
                "Alex Morgan",
                0.9,
                rectangle([50, 40, 160, 60]),
                words=[
                    Word("Alex", 0, 4, rectangle([50, 40, 90, 60])),
                    Word("Morgan", 5, 11, rectangle([94, 40, 160, 60])),
                ],
            )
        ]


def test_vlm_api_reports_mode_partial_batch_and_runtime_failure():
    settings = Settings(pipeline_mode="vlm-direct")
    reader = Reader()
    pipeline = VLMPipeline(settings, reader)
    with TestClient(create_app(pipeline, settings)) as client:
        assert client.get("/api/health").json()["pipeline_mode"] == "vlm-direct"
        response = client.post(
            "/api/process",
            files=[
                ("files", ("fictional.png", fixture_image()[1], "image/png")),
                ("files", ("broken.png", b"invalid", "image/png")),
            ],
        )
        first, second = response.json()["documents"]
        assert first["status"] == "needs_review"
        assert first["text_scope"] == "detected_fields"
        assert first["coverage"]["accepted"] == 1
        assert second["status"] == "error"
        assert response.headers["cache-control"] == "no-store"
        assert "connect-src 'self'" in response.headers["content-security-policy"]
        reader.failure = "readiness"
        assert client.get("/api/health").status_code == 503


def test_degenerate_model_box_does_not_discard_other_committed_masks():
    reader = Reader([candidate(), candidate(box=[1, 1, 1.00001, 1.00001])])
    result = VLMPipeline(Settings(pipeline_mode="vlm-direct"), reader).process(
        fixture_image()[1], "fictional.png"
    )
    assert result.coverage.accepted == 1
    assert any("invalid image boundaries" in item.reason for item in result.review_regions)
    assert not result.coverage.budget_exhausted


def test_manual_polygon_outside_source_is_rejected():
    with pytest.raises(ValueError, match="source bounds"):
        render_masks(fixture_image()[0], [], [rectangle([-2, 0, 10, 10])])


def test_stroke_completion_is_bounded_and_does_not_swallow_an_adjacent_label():
    image = Image.new("RGB", (100, 60), "white")
    draw = ImageDraw.Draw(image)
    draw.rectangle([30, 20, 70, 40], fill="blue")
    polygon = complete_edge_strokes(image, rectangle([29, 19, 71, 36]))
    assert polygon == rectangle([28, 18, 72, 41])
    draw.rectangle([72, 20, 74, 40], fill="green")
    assert complete_edge_strokes(image, rectangle([29, 19, 71, 36])) is None
    assert complete_edge_strokes(image, rectangle([29, 19, 71, 30])) is None


def test_local_views_cover_edges_and_round_trip_to_original():
    image = Image.new("RGB", (1700, 2300))
    settings = Settings(vlm_tile_side=896, vlm_max_views=30)
    views, omitted = plan_views(image, settings)
    assert not omitted
    coverage = np.zeros((image.height, image.width), dtype=bool)
    for view in views[1:]:
        x0, y0, x1, y1 = view.source_box
        coverage[y0:y1, x0:x1] = True
        assert np.allclose(
            view.map_box((0, 0, 1000, 1000)), rectangle([x0, y0, x1 - 1, y1 - 1]), atol=1
        )
    assert coverage.all()


def test_proposals_keep_occurrence_role_disagreement_visible():
    view = view_for(Image.new("RGB", (400, 160)), (0, 0, 400, 160), "page")
    proposals = []
    add_proposals(proposals, Scan(complete=True, regions=[candidate()]), view, 10)
    add_proposals(
        proposals,
        Scan(
            complete=True,
            regions=[candidate(role="provider", action="preserve", evidence="provider_label")],
        ),
        view,
        10,
    )
    assert len(proposals) == 1 and proposals[0].conflict


@pytest.mark.parametrize("box", [[0, 0, 1001, 50], [50, 50, 10, 100], [0, 0, float("nan"), 1]])
def test_invalid_generated_boxes_are_rejected(box):
    with pytest.raises(ValidationError):
        candidate(box=box)


def test_policy_preserves_dates_and_requires_role_evidence():
    assert policy_action(candidate(kind="DATE")) == "preserve"
    assert policy_action(candidate(role="unknown")) == "review"
    assert (
        policy_action(candidate(role="provider", action="preserve", evidence="provider_label"))
        == "preserve"
    )
    assert (
        policy_action(candidate(role="provider", action="preserve", evidence="patient_label"))
        == "review"
    )
    assert policy_action(candidate(role="provider", action="mask")) == "review"
    assert policy_action(candidate(kind="IDENTIFIER", action="preserve")) == "mask"
    assert policy_action(candidate(kind="IDENTIFIER", action="review")) == "review"


def test_grounded_masks_only_supported_value_and_keeps_clinical_pixels():
    source, data = fixture_image()
    reader = Reader()
    result = VLMPipeline(Settings(pipeline_mode="vlm-grounded"), reader, OCR()).process(
        data, "x.png"
    )
    output = Image.open(BytesIO(base64.b64decode(result.masked_image_base64)))
    assert output.getpixel((75, 50)) == (0, 0, 0)
    assert output.getpixel((240, 50)) == source.getpixel((240, 50))
    assert Verification not in reader.calls
    assert result.pipeline_mode == "vlm-grounded" and result.coverage.accepted == 1
    assert result.entities[0].text == "Alex Morgan" and not output.info


def test_direct_mode_uses_visual_verification_without_loading_ocr():
    source, data = fixture_image()
    reader = Reader()
    result = VLMPipeline(Settings(pipeline_mode="vlm-direct"), reader).process(data, "x.png")
    output = Image.open(BytesIO(base64.b64decode(result.masked_image_base64)))
    assert Verification in reader.calls and result.coverage.accepted == 1
    assert output.getpixel((80, 50)) == (0, 0, 0)
    assert output.getpixel((240, 50)) == source.getpixel((240, 50))


def test_audit_failure_preserves_accepted_and_manual_masks():
    source, data = fixture_image()
    result = VLMPipeline(
        Settings(pipeline_mode="vlm-grounded"), Reader(failure=Audit), OCR()
    ).process(data, "x.png", manual_polygons=[rectangle([300, 80, 330, 100])])
    output = Image.open(BytesIO(base64.b64decode(result.masked_image_base64)))
    assert output.getpixel((75, 50)) == output.getpixel((310, 90)) == (0, 0, 0)
    assert any(r.stage == "audit" for r in result.review_regions)
    assert result.status == "needs_review" and not result.coverage.audit_completed


def test_failed_boundary_or_changed_reading_is_reviewed_without_broad_mask():
    source, data = fixture_image()
    result = VLMPipeline(Settings(pipeline_mode="vlm-direct"), Reader(changed_text=True)).process(
        data, "x.png"
    )
    output = Image.open(BytesIO(base64.b64decode(result.masked_image_base64)))
    assert np.array_equal(np.asarray(source), np.asarray(output))
    assert result.review_regions and result.coverage.accepted == 0


def test_whole_line_box_is_not_borrowed_for_partial_value():
    item = Proposal("one", candidate(), rectangle([50, 40, 160, 60]))
    line = Line(
        "Alex Morgan Take 5 mg",
        0.9,
        rectangle([50, 40, 360, 60]),
        words=[Word("Alex Morgan Take 5 mg", 0, 21, rectangle([50, 40, 360, 60]))],
    )
    assert not ocr_polygons(item, [line], (400, 160))


def test_missing_model_output_is_error_not_successful_unmasked_page():
    _, data = fixture_image()
    with pytest.raises(VLMError, match="No page view"):
        VLMPipeline(Settings(pipeline_mode="vlm-direct"), Reader(failure=Scan)).process(
            data, "x.png"
        )


def test_legacy_automatic_mask_is_not_implicitly_committed():
    source, data = fixture_image()
    result = VLMPipeline(Settings(pipeline_mode="vlm-direct"), Reader(regions=[])).process(
        data, "x.png"
    )
    output = Image.open(BytesIO(base64.b64decode(result.masked_image_base64)))
    assert np.array_equal(np.asarray(source), np.asarray(output))
    assert result.status == "needs_review" and result.coverage.accepted == 0


def test_budget_reports_partial_coverage_and_keeps_manual_mask():
    _, data = fixture_image()
    settings = Settings(pipeline_mode="vlm-direct", vlm_max_calls=2)
    result = VLMPipeline(settings, Reader()).process(
        data, "x.png", manual_polygons=[rectangle([300, 80, 330, 100])]
    )
    output = Image.open(BytesIO(base64.b64decode(result.masked_image_base64)))
    assert output.getpixel((310, 90)) == (0, 0, 0)
    assert result.coverage.budget_exhausted and result.review_regions


def test_renderer_never_commits_rejected_or_unresolved_proposals():
    image, _ = fixture_image()
    proposal = Proposal(
        "one",
        candidate(),
        rectangle([50, 40, 160, 60]),
        state="unresolved",
        polygons=[rectangle([50, 40, 160, 60])],
    )
    output, _ = render_masks(image, [proposal])
    assert np.array_equal(np.asarray(image), np.asarray(output))
