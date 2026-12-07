import pytest
from PIL import Image
from pydantic import ValidationError

from app.evaluation import EvaluationCorpus, EvaluationPage, measure_page


def page(**updates):
    return EvaluationPage.model_validate(
        {
            "id": "fictional",
            "image": "fictional.png",
            "width": 20,
            "height": 20,
            "patient_group": "fictional",
            "split": "development",
            "provenance": "synthetic",
            "annotations": [
                {
                    "id": "name",
                    "polygon": [[1, 1], [5, 1], [5, 5], [1, 5]],
                    "kind": "NAME",
                    "role": "patient",
                    "action": "mask",
                },
                {
                    "id": "dose",
                    "polygon": [[10, 10], [15, 10], [15, 15], [10, 15]],
                    "kind": "CLINICAL",
                    "role": "clinical",
                    "action": "preserve",
                },
            ],
            **updates,
        }
    )


def test_original_black_ink_is_not_a_completed_field():
    image = Image.new("RGB", (20, 20), "black")
    result = measure_page(
        page(), image, image, "application-preserve-dates", mask_bitmap=Image.new("L", image.size)
    )
    assert result["leaked_ink_pixels"] == 25
    assert result["incomplete_fields"] == 1
    assert result["changed_preservation_ink_pixels"] == 0


def test_failures_keep_sensitive_denominators_and_do_not_claim_preservation():
    image = Image.new("RGB", (20, 20), "navy")
    result = measure_page(page(), image, image, "application-preserve-dates", completed=False)
    assert result["evaluated_fields"] == result["incomplete_fields"] == 1
    assert result["leaked_ink_pixels"] == result["sensitive_ink_pixels"]
    assert result["changed_preservation_ink_pixels"] is None


@pytest.mark.parametrize("split", ["validation", "test"])
def test_development_exposure_cannot_be_relabelled_as_held_out(split):
    with pytest.raises(ValidationError, match="Development-exposed"):
        EvaluationCorpus(
            policy="application-preserve-dates",
            pages=[page(split=split, previously_used_for_development=True)],
        )


def test_patient_cannot_cross_partitions():
    with pytest.raises(ValidationError, match="multiple partitions"):
        EvaluationCorpus(
            policy="application-preserve-dates", pages=[page(), page(id="second", split="test")]
        )
