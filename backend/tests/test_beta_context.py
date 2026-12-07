from PIL import Image

from app.config import Settings
from app.document_structure import carry_sensitive_text, check_name_anchors, extend_fields
from app.handwriting import CropTarget, HandwritingRecognizer, Reading, safe_reading, targets_for
from app.layout import field_entities, locate_fields, rectangle
from app.pipeline import join_lines
from app.schemas import Entity, Line


def row(text, x, y, width=100, confidence=0.99):
    return Line(text, confidence, rectangle(x, y, x + width, y + 20), region_id=f"r-{x}-{y}")


def test_wrapped_name_gets_separate_geometry_with_context_support(detector):
    lines = [row("Patient name:", 10, 10), row("Alex", 130, 10), row("Morgan", 120, 43)]
    text = join_lines(lines)
    fields = locate_fields(text, lines, (600, 400))
    extended, relations, _ = extend_fields(text, lines, fields, detector, (600, 400))
    assert any(area.line_index == 2 and area.kind == "NAME" for area in extended)
    assert any(relation.target_id == lines[2].region_id for relation in relations)
    assert "Morgan" in [entity.text for entity in field_entities(text, extended)]


def test_name_continuation_stops_at_clinical_instruction(detector):
    lines = [row("Patient name:", 10, 10), row("Alex", 130, 10), row("Take 5 mg", 120, 43)]
    text = join_lines(lines)
    fields = locate_fields(text, lines, (600, 400))
    extended, _, _ = extend_fields(text, lines, fields, detector, (600, 400))
    assert not any(area.line_index == 2 for area in extended)


def test_reorganized_text_carries_sensitivity_but_preserves_dates():
    original = [row("Patient Alex", 10, 10)]
    join_lines(original)
    entities = [Entity(kind="NAME", text="Alex", start=8, end=12, source="field")]
    revised = [row("A1ex 14/03/1987", 10, 10)]
    join_lines(revised)
    carried = carry_sensitive_text(original, entities, revised)
    assert carried and all("14/03/1987" not in item.text for item in carried)


def test_beta_checks_high_confidence_patient_fields():
    lines = [row("Name:", 10, 10), row("Alex Morgan", 130, 10)]
    text = join_lines(lines)
    fields = locate_fields(text, lines, (600, 400))
    targets, _ = targets_for(lines, fields, Settings(pipeline_mode="beta"))
    assert len(targets) == 1 and targets[0].confidence == 0.99


def test_sensitivity_does_not_spread_to_overlapping_neighbor():
    original = [row("Alex Morgan", 10, 10), row("Clinical note", 10, 22)]
    text = join_lines(original)
    entities = [Entity(kind="NAME", text="Alex Morgan", start=0, end=11, source="ner")]
    carried = carry_sensitive_text(original, entities, original)
    assert all(entity.end <= 11 for entity in carried)
    assert "Clinical note" in text


def test_weak_recovered_honorific_is_a_review_candidate():
    lines = [row("ms", 10, 10, confidence=0.24), row("Clinical writing", 130, 10)]
    lines[0].provenance = "retry-1"
    join_lines(lines)
    entity = Entity(
        kind="NAME",
        text=lines[1].text,
        start=lines[1].start,
        end=lines[1].end,
        source="patient-form",
    )
    accepted, reviews = check_name_anchors([entity], lines, (600, 400))
    assert not accepted and len(reviews) == 1


def test_new_ner_name_needs_role_evidence_but_patient_prefix_is_supported():
    lines = [row("Patient Alex Morgan", 10, 10)]
    join_lines(lines)
    entity = Entity(kind="NAME", text="Alex Morgan", start=8, end=19, source="ner")
    assert check_name_anchors([entity], lines, (600, 400))[0] == [entity]
    unknown = [row("Alex Morgan", 10, 10)]
    join_lines(unknown)
    entity = entity.model_copy(update={"start": 0, "end": 11})
    accepted, reviews = check_name_anchors([entity], unknown, (600, 400))
    assert not accepted and reviews


def test_beta_numeric_token_change_is_not_accepted():
    target = CropTarget(0, 0, 9, rectangle(0, 0, 100, 20), "TEXT", "Take 5 mg", 0.5)
    assert not safe_reading(target, Reading("Take 15 mg", 0.99), Settings(pipeline_mode="beta"))


def test_disagreement_between_crop_variants_keeps_original():
    class Reader:
        name = "test"
        calls = 0

        def read(self, crops):
            self.calls += 1
            return [Reading("Alex" if self.calls == 1 else "Alec", 0.99)]

    lines = [row("Name:", 10, 10), row("A1ex", 130, 10, confidence=0.4)]
    text = join_lines(lines)
    fields = locate_fields(text, lines, (600, 400))
    recognizer = HandwritingRecognizer(Settings(pipeline_mode="beta"), Reader())
    revised, _, reviews, _ = recognizer.recognize(
        Image.new("RGB", (600, 400), "white"), text, lines, [], fields
    )
    assert revised[1].text == "A1ex" and not reviews[0].applied
    assert set(reviews[0].alternatives) == {"Alex", "Alec"}
    assert reviews[0].box == [130, 10, 230, 30]
