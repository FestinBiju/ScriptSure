"""Fictional cases for patient/provider roles and corrupted handwritten fields."""

import pytest

from app.phi import masked_text
from app.pipeline import join_lines
from app.schemas import Line


@pytest.mark.parametrize(
    "provider",
    [
        "DR. (MRS.) MAYA R. SHAH",
        "Dr. Jane Smith\nMBBS, Reg. No. 123456\nCedar Clinic\n18 Cedar Road\nBoston, MA 02108",
        "Physician:\nJane Smith\nPhone: +1 (202) 555-0199",
        "Provider name: Jane Smith\nProvider address: 18 Cedar Road, Boston, MA 02108",
        "Doctor: Jane Smith\nDOB: 1987",
    ],
)
def test_provider_block_is_retained_but_patient_is_masked(detector, provider):
    text = provider + "\nPatient name: Alex Morgan\nDOB: 14/03/1987"
    output = masked_text(text, detector.analyze(text))
    assert provider in output
    assert "Alex Morgan" not in output and "14/03/1987" in output


@pytest.mark.parametrize(
    "text,masked,retained",
    [
        ("Physician: Jane Smith; Patient: Alex Morgan", "Alex Morgan", "Jane Smith"),
        ("Patient: Alex Morgan; Physician: Jane Smith", "Alex Morgan", "Jane Smith"),
        ("Patient name: Dr. Jane Smith", "Jane Smith", "Patient name:"),
        ("Name: Dr. Jane Smith", "Jane Smith", "Name:"),
        ("Address: 18 Cedar Dr.", "18 Cedar Dr.", "Address:"),
        ("Address: 18 Hospital Road", "18 Hospital Road", "Address:"),
        ("Employer: Central Hospital", "Central Hospital", "Employer:"),
        (
            "Patient name Alex Morgan Height 170 cm Weight 70 kg",
            "Alex Morgan",
            "Height 170 cm Weight 70 kg",
        ),
        (
            "Doctor: Alex Morgan\nPatient: Alex Morgan",
            "Patient: Alex Morgan",
            "Doctor: Alex Morgan",
        ),
    ],
)
def test_field_role_wins_over_titles_and_repeated_names(detector, text, masked, retained):
    output = masked_text(text, detector.analyze(text))
    assert masked not in output
    assert retained in output


@pytest.mark.parametrize(
    "text,kind,value",
    [
        ("SSN: 123-45-6789", "SSN", "123-45-6789"),
        ("Social Security Number: 123456789", "SSN", "123456789"),
        ("SSN 123456789", "SSN", "123456789"),
        ("SSN: XXX-XX-6789", "SSN", "XXX-XX-6789"),
        ("MRN: AB123456", "IDENTIFIER", "AB123456"),
        ("Patient ID P123456", "IDENTIFIER", "P123456"),
        ("UHID343755", "IDENTIFIER", "343755"),
        ("Medical record number: 894513", "IDENTIFIER", "894513"),
        ("Aadhaar: 1234 5678 9012", "IDENTIFIER", "1234 5678 9012"),
    ],
)
def test_sensitive_identifiers_and_ocr_corrupted_dates(detector, text, kind, value):
    entities = detector.analyze(text)
    assert any(e.kind == kind and e.text == value for e in entities), entities


def test_measurements_and_duration_are_not_identifiers(detector):
    text = (
        "Height: 170 cm\nWeight: 70 kg\nBP: 120/80\nPulse: 80\n"
        "Temperature: 98.6 F\nRest for 15 days\nDate: 2024\n"
        "Dose: 500 mg\nRNA: 123456789\nMRNA12345"
    )
    assert detector.analyze(text) == []


def test_split_handwriting_uses_name_label_geometry(detector):
    # Deliberately OCR-corrupted fictional tokens that need not be recognized by NER.
    def row(text, x, y, width):
        return Line(text, 0.8, [[x, y], [x + width, y], [x + width, y + 30], [x, y + 30]])

    lines = [
        row("Mr./Mrs.", 40, 70, 120),
        row("Alxq", 240, 65, 100),
        row("Morgn", 400, 63, 120),
        row("Dengue Fever", 200, 130, 220),
        row("DR. (MRS.) MAYA SHAH", 300, 400, 350),
    ]
    text = join_lines(lines)
    entities = detector.analyze(text, lines)
    assert [(e.kind, e.text) for e in entities] == [("NAME", "Alxq"), ("NAME", "Morgn")]
    output = masked_text(text, entities)
    assert "Mr./Mrs." in output and "Dengue Fever" in output and "MAYA SHAH" in output


def test_clinic_does_not_consume_later_patient_address(detector):
    text = (
        "Dr. Jane Smith\nCedar Clinic\nAddress: 18 Cedar Road\nBoston, MA 02108\n"
        "Patient: Alex Morgan\nAddress: 23 Maple Lane\nSpringfield, IL 62704"
    )
    output = masked_text(text, detector.analyze(text))
    for value in ("Jane Smith", "18 Cedar Road", "Boston", "02108"):
        assert value in output
    for value in ("Alex Morgan", "23 Maple Lane", "Springfield", "62704"):
        assert value not in output


def test_spaced_letterhead_contact_rows_still_belong_to_provider(detector):
    values = [
        "Cedar Clinic",
        "18 Cedar Road, Boston, MA 02108",
        "Phone: +1 (202) 555-0199",
        "Patient: Alex Morgan",
    ]
    lines = [
        Line(value, 0.99, [[60, y], [800, y], [800, y + 30], [60, y + 30]])
        for value, y in zip(values, (100, 200, 300, 400))
    ]
    text = join_lines(lines)
    output = masked_text(text, detector.analyze(text, lines))
    for value in values[:3]:
        assert value in output
    assert "Alex Morgan" not in output
