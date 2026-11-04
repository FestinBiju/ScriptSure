from dataclasses import asdict

import pytest

from app.pipeline import join_lines
from app.refinement import (
    Reading,
    Target,
    apply_readings,
    date_readings,
    select_reading,
    targets_for,
)
from app.schemas import Entity, HandwritingReview, Line, Word


def target(value="Jahn", kind="NAME", confidence=0.70):
    return Target(kind, 0, len(value), value, confidence, [[0, 0], [100, 0], [100, 30], [0, 30]])


def test_repeated_variants_from_one_reader_are_not_independent_agreement():
    review = select_reading(target(), [Reading("John", 0.99, "same-model")] * 8)
    assert review is not None and not review.applied and review.reading == "Jahn"


def test_independent_consensus_can_improve_a_low_confidence_name():
    review = select_reading(target(), [Reading("John", 0.94, "one"), Reading("John", 0.95, "two")])
    assert review.applied and review.reading == "John"


def test_high_confidence_name_is_not_replaced_by_different_reader():
    review = select_reading(
        target("John", confidence=0.99),
        [Reading("Joan", 0.98, "one"), Reading("Joan", 0.98, "two")],
    )
    assert not review.applied and review.reading == "John"


@pytest.mark.parametrize(
    "value,expected",
    [
        ("251412024", {"25/4/2024": True}),
        ("24/412024", {"24/4/2024": True}),
        ("29/2/2024", {"29/2/2024": False}),
        ("29/2/2023", {}),
        ("2412412024", {}),
        ("2024", {}),
        ("500 mg", {}),
    ],
)
def test_date_separator_interpretation_validates_calendar(value, expected):
    assert date_readings(value) == expected


def test_ambiguous_numeric_date_is_not_silently_normalized():
    assert len(date_readings("111112024")) == 2
    assert (
        select_reading(
            target("111112024", "DATE"),
            [Reading("111112024", 0.99, "one"), Reading("111112024", 0.99, "two")],
        )
        is None
    )


def test_separator_inference_is_explicit_and_year_is_preserved():
    review = select_reading(
        target("251412024", "DATE"),
        [Reading("251412024", 0.97, "one"), Reading("25/412024", 0.95, "two")],
    )
    assert review.applied and review.reading == "25/4/2024" and "inferred" in review.reason
    conflict = select_reading(
        target("251412024", "DATE"),
        [Reading("25/4/2025", 0.99, "one"), Reading("25/4/2025", 0.99, "two")],
    )
    assert not conflict.applied


def test_transcription_changes_rebase_spans_and_do_not_mutate_coordinates():
    text = "Jahn\n251412024\nLi"
    entities = [
        Entity(kind="NAME", text="Jahn", start=0, end=4, source="field"),
        Entity(kind="NAME", text="Li", start=15, end=17, source="field"),
    ]
    targets = [target(), Target("DATE", 5, 14, "251412024", 0.7, [])]
    reviews = [
        HandwritingReview(
            kind="NAME", original="Jahn", reading="Jonathan", applied=True, reason="test"
        ),
        HandwritingReview(
            kind="DATE", original="251412024", reading="25/4/2024", applied=True, reason="test"
        ),
    ]
    before = [asdict(t) for t in targets]
    updated, rebased = apply_readings(text, entities, list(zip(targets, reviews)))
    assert updated == "Jonathan\n25/4/2024\nLi"
    assert [updated[e.start : e.end] for e in rebased] == ["Jonathan", "Li"]
    assert [asdict(t) for t in targets] == before


def test_only_uncertain_name_values_and_suspect_dates_are_recropped(detector):
    values = ["Patient: Jahn", "DOB: 251412024", "Doctor: Jane Smith", "Weight: 70 kg"]
    lines = []
    for index, value in enumerate(values):
        words = []
        cursor = 0
        for offset, token in enumerate(value.split()):
            start = value.index(token, cursor)
            cursor = start + len(token)
            x, y = offset * 100, index * 60
            words.append(
                Word(
                    token, start, cursor, [[x, y], [x + 90, y], [x + 90, y + 30], [x, y + 30]], 0.7
                )
            )
        lines.append(
            Line(
                value,
                0.7,
                [[0, index * 60], [400, index * 60], [400, index * 60 + 30], [0, index * 60 + 30]],
                words,
            )
        )
    text = join_lines(lines)
    targets = targets_for(text, lines, detector.analyze(text, lines))
    assert [(t.kind, t.original) for t in targets] == [("NAME", "Jahn"), ("DATE", "251412024")]


def test_no_word_alignment_means_no_speculative_crop(detector):
    lines = [Line("Patient: Jahn", 0.7, [[0, 0], [200, 0], [200, 30], [0, 30]])]
    text = join_lines(lines)
    assert targets_for(text, lines, detector.analyze(text, lines)) == []
