import numpy as np
import pytest
from PIL import Image, ImageDraw
from pydantic import ValidationError

from app.evaluation import (
    Annotation,
    EvaluationCorpus,
    EvaluationPage,
    ReferenceLine,
    measure_page,
    policy_action,
    reading_metrics,
)
from app.geometry import Transform, polygon_iou, rectify, validated_polygon
from app.layout import rectangle
from app.schemas import Line


def page(**updates):
    return EvaluationPage(
        id="fictional",
        image="fictional.png",
        width=100,
        height=100,
        patient_group="fictional",
        split="development",
        provenance="synthetic",
        **updates,
    )


def test_transform_composition_and_rectification_preserve_source_coordinates():
    image = Image.new("RGB", (160, 100), "white")
    polygon = [[20, 20], [140, 30], [136, 70], [16, 60]]
    crop, transform = rectify(image, polygon, padding=5)
    mapped = transform.map(polygon)
    assert crop.width > 120 and crop.height > 40
    assert np.allclose(transform.inverse().map(mapped), polygon, atol=1e-6)
    tile = Transform.translation(-10, -15)
    assert np.allclose(tile.then(transform).map(polygon), transform.map(tile.map(polygon)))
    assert polygon_iou(polygon, polygon) == pytest.approx(1)


@pytest.mark.parametrize(
    "polygon",
    [
        [[0, 0], [5, 5], [0, 5], [5, 0]],
        [[0, 0], [0, 0], [0, 0], [0, 0]],
        [[0, 0], [float("nan"), 0], [4, 4], [0, 4]],
    ],
)
def test_invalid_polygons_are_rejected(polygon):
    with pytest.raises(ValueError):
        validated_polygon(polygon)


def test_corpus_rejects_patient_leakage_and_exposed_test_data():
    first = page()
    second = first.model_copy(update={"id": "other", "split": "test"})
    with pytest.raises(ValidationError, match="multiple partitions"):
        EvaluationCorpus(policy="application-preserve-dates", pages=[first, second])
    second.previously_used_for_development = True
    with pytest.raises(ValidationError, match="Development-exposed"):
        EvaluationCorpus(policy="application-preserve-dates", pages=[second])


def test_policy_views_do_not_mutate_date_annotations():
    date = Annotation(
        id="date", polygon=rectangle(1, 1, 9, 9), kind="DATE_TIME", role="patient", action="mask"
    )
    assert policy_action(date, "application-preserve-dates") == "preserve"
    assert policy_action(date, "dataset-mask-dates") == "mask"
    assert date.action == "mask"


def test_partial_mask_clinical_damage_and_failure_are_separate():
    source = Image.new("RGB", (100, 100), "white")
    draw = ImageDraw.Draw(source)
    draw.rectangle((10, 10, 30, 30), fill=(40, 60, 90))
    draw.rectangle((60, 10, 80, 30), fill=(40, 60, 90))
    annotated = page(
        annotations=[
            Annotation(id="name", polygon=rectangle(10, 10, 30, 30), kind="NAME", action="mask"),
            Annotation(
                id="clinical", polygon=rectangle(60, 10, 80, 30), kind="TEXT", action="preserve"
            ),
        ]
    )
    output = source.copy()
    ImageDraw.Draw(output).rectangle((10, 10, 29, 30), fill="black")
    ImageDraw.Draw(output).point((60, 10), fill="black")
    measured = measure_page(annotated, source, output, "application-preserve-dates")
    assert measured["incomplete_fields"] == 1
    assert measured["leaked_ink_pixels"] == 21
    assert measured["changed_preservation_ink_pixels"] == 1
    failed = measure_page(annotated, source, source, "application-preserve-dates", completed=False)
    assert failed["leaked_ink_pixels"] == 441
    assert failed["changed_preservation_ink_pixels"] is None


def test_missing_line_transcription_counts_as_deletions_and_absent_truth_is_unavailable():
    references = [ReferenceLine(id="a", polygon=rectangle(1, 1, 50, 15), text="Alex Morgan")]
    result = reading_metrics(references, [])
    assert result["cer_on_reference_lines"] == 1
    assert result["matched_lines"] == 0
    actual = [Line("Alex Morgan", 0.9, references[0].polygon)]
    assert reading_metrics(references, actual)["exact_lines"] == 1
    assert reading_metrics(None, actual) == {"available": False}


@pytest.mark.parametrize("diagnostic", ["gold-lines", "gold-text", "gold-phi"])
def test_reference_diagnostics_run_without_inventing_annotation_text(detector, diagnostic):
    import importlib.util
    from io import BytesIO
    from pathlib import Path

    from app.config import Settings
    from app.pipeline import Pipeline

    script = Path(__file__).resolve().parents[2] / "scripts" / "evaluate_beta.py"
    spec = importlib.util.spec_from_file_location("beta_evaluator", script)
    evaluator = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(evaluator)
    polygon = rectangle(5, 5, 95, 25)
    annotated = page(
        lines=[ReferenceLine(id="line", polygon=polygon, text="Patient: Alex Morgan")],
        annotations=[Annotation(id="name", polygon=polygon, kind="NAME", action="mask")],
    )

    class OCR:
        name = "fixture"

        def recognize_regions(self, image, polygons):
            return [Line("Patient: Alex Morgan", 0.99, polygon) for polygon in polygons]

    source = Image.new("RGB", (100, 100), "white")
    ImageDraw.Draw(source).rectangle((10, 10, 80, 20), fill="blue")
    data = BytesIO()
    source.save(data, "PNG")
    settings = Settings()
    _, output, _ = evaluator.evaluate_one(
        annotated, data.getvalue(), Pipeline(OCR(), detector, settings), settings, diagnostic
    )
    assert output.getpixel((50, 15)) == (0, 0, 0)


def test_corpus_import_does_not_invent_provider_roles():
    import importlib.util
    from pathlib import Path

    path = Path(__file__).resolve().parents[2] / "scripts" / "prepare_beta_corpus.py"
    spec = importlib.util.spec_from_file_location("prepare_beta_corpus", path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    assert module.preservation_role({"role": "clinical"}) == "clinical"
    assert module.preservation_role({"role": "provider"}) == "provider"
    assert module.preservation_role({"role": "form_title"}) == "unknown"
    assert module.preservation_role({"role": "clinical_exam"}) == "unknown"
