import base64
from io import BytesIO

import numpy as np
import pytest
from PIL import Image, ImageDraw

from app.pipeline import join_lines, redact
from app.schemas import Entity, Line, Word


def overlapping_fixture(connected=False, detached_mark=False):
    source = Image.new("RGB", (220, 120), "white")
    ink = ImageDraw.Draw(source)
    # Clinical glyph with a long descender entering the date's OCR rectangle.
    ink.line([(60, 20), (100, 20), (100, 48)], fill="blue", width=3)
    ink.line([(70, 60), (130, 60)], fill="red", width=5)
    if connected:
        ink.line([(100, 48), (100, 60)], fill="red", width=3)
    if detached_mark:
        ink.rectangle((103, 39, 104, 40), fill="red")
        ink.rectangle((100, 50, 102, 52), fill="red")
    clinical = Line("Dengue", 0.9, [[50, 10], [150, 10], [150, 42], [50, 42]])
    polygon = [[60, 38], [140, 38], [140, 80], [60, 80]]
    date = Line("241412024", 0.9, polygon, [Word("241412024", 0, 9, polygon)])
    lines = [clinical, date]
    join_lines(lines)
    entity = Entity(kind="DATE", text=date.text, start=date.start, end=date.end, source="test")
    return source, lines, entity


def export(source, lines, entities):
    encoded, _, _ = redact(source, lines, entities)
    return np.asarray(Image.open(BytesIO(base64.b64decode(encoded))))


def test_clinical_descender_survives_while_all_sensitive_ink_is_destroyed():
    source, lines, entity = overlapping_fixture()
    original = np.asarray(source)
    output = export(source, lines, [entity])
    clinical = np.all(original == [0, 0, 255], axis=2)
    sensitive = np.all(original == [255, 0, 0], axis=2)
    assert np.array_equal(output[clinical], original[clinical])
    assert (output[sensitive] == 0).all()


@pytest.mark.parametrize("connected,detached_mark", [(True, False), (False, True)])
def test_connected_or_unassigned_sensitive_strokes_are_never_restored(connected, detached_mark):
    source, lines, entity = overlapping_fixture(connected, detached_mark)
    original = np.asarray(source)
    output = export(source, lines, [entity])
    sensitive = np.all(original == [255, 0, 0], axis=2)
    assert (output[sensitive] == 0).all()
    if detached_mark:
        clinical = np.all(original == [0, 0, 255], axis=2)
        assert np.array_equal(output[clinical], original[clinical])


def test_overlapping_phi_masks_cannot_be_undone():
    source, lines, entity = overlapping_fixture()
    clinical = lines[0]
    second = Entity(kind="NAME", text=clinical.text, start=0, end=clinical.end, source="test")
    output = export(source, lines, [second, entity])
    original = np.asarray(source)
    all_ink = np.any(original != 255, axis=2)
    assert (output[all_ink] == 0).all()
