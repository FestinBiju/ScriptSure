import pytest

from app.phi import masked_text


@pytest.mark.parametrize(
    "text,kind,expected",
    [
        ("Patient name: Alex Morgan", "NAME", "Alex Morgan"),
        ("Mother: Mira Rao", "NAME", "Mira Rao"),
        ("Employer: Northstar Studio", "NAME", "Northstar Studio"),
        ("Patient name:\nAlex Morgan\nDOB: 14/03/1987", "NAME", "Alex Morgan"),
        ("Patient name: Alex Morgan DOB: 14/03/1987", "NAME", "Alex Morgan"),
        ("John Smith lives in Boston.", "NAME", "John Smith"),
        ("City: Springfield", "GEOGRAPHIC", "Springfield"),
        ("County: Fairfax County", "GEOGRAPHIC", "Fairfax County"),
        ("Postal code: 560001", "GEOGRAPHIC", "560001"),
        ("Address: 18 Cedar Lane, Springfield, Illinois 62704", "GEOGRAPHIC", "62704"),
        ("Phone: +1 (202) 555-0187", "PHONE", "+1 (202) 555-0187"),
        ("Mobile: +91 98765 43210", "PHONE", "+91 98765 43210"),
    ],
)
def test_categories(detector, text, kind, expected):
    entities = detector.analyze(text)
    assert any(e.kind == kind and expected in e.text for e in entities), entities
    assert expected not in masked_text(text, entities)


def test_states_years_and_clinical_values_are_retained(detector):
    text = "State: California\nCountry: India\nYear: 2026\nDOB: 1987\nBP: 120/80\nDose: 500 mg"
    assert detector.analyze(text) == []


@pytest.mark.parametrize(
    "value",
    [
        "Seen on 23 October 2026.",
        "DOB: 14/03/1987",
        "Visit: 2026-10-23",
        "Appointment: 10/23",
        "Date 251412024",
        "from2412412024 to",
        "DOB: January 12, 1987",
        "Birth date: 14031987",
        "Admission: 03/05/2026",
    ],
)
def test_dates_are_retained_under_current_masking_policy(detector, value):
    text = f"Patient: Alex Morgan\n{value}\nPhone: 202-555-0187"
    entities = detector.analyze(text)
    result = masked_text(text, entities)
    assert value in result
    assert "Alex Morgan" not in result and "555-0187" not in result
    assert all(e.kind != "DATE" for e in entities)


def test_repeat_names_and_non_phi_text(detector):
    text = (
        "Patient name: Alex Morgan\nAlex Morgan reports mild cough.\nRest and maintain hydration."
    )
    result = masked_text(text, detector.analyze(text))
    assert "Alex Morgan" not in result
    assert "Rest and maintain hydration." in result


def test_provider_label_is_not_patient(detector):
    text = "Physician: John Smith\nPatient name: Alex Morgan"
    result = masked_text(text, detector.analyze(text))
    assert "John Smith" in result
    assert "Alex Morgan" not in result


def test_spans_do_not_overlap_and_match_source(detector):
    text = "Patient name: Alex Morgan\nDOB: 01/02/1987\nPhone: 202-555-0187"
    entities = detector.analyze(text)
    assert all(text[e.start : e.end] == e.text for e in entities)
    assert all(a.end <= b.start for a, b in zip(entities, entities[1:]))


def test_multiline_postal_address(detector):
    text = "Address:\n18 Cedar Lane\nSpringfield, IL 62704\nDOB: 1987"
    result = masked_text(text, detector.analyze(text))
    assert "62704" not in result
    assert "Springfield" not in result
    assert "1987" in result


def test_explicit_city_is_masked_even_if_it_shares_a_state_name(detector):
    text = "City: Georgia\nState: Vermont"
    result = masked_text(text, detector.analyze(text))
    assert "Georgia" not in result
    assert "Vermont" in result


@pytest.mark.parametrize(
    "clinical",
    [
        "Melformin 250 mg - Aflcr meals\nDr. F. Jomez",
        "Losarian 250 mg - After meals\nDr. M.Lee",
        "Prednisone 25 mg - Aflcr meals",
        "Acclaminophen 250 mg - Bcforc meals",
        "GLUCOSE PROFILE - RBS\n345",
        "ELECTROLYTES - SODIUM\n139\n140\n143",
        "TOTAL WBC COUNT\n666011900\n9620",
        "TSH\n1.1370.35-5.50",
        "TSH\n1.137(0.35-5.50)",
        "SGPT\nBasys.\n5",
        "Dinofex",
        "DEN/XIL",
    ],
)
def test_observed_handwriting_ocr_does_not_mask_clinical_text(detector, clinical):
    # Actual OCR transcripts from the public evaluation samples, including errors.
    assert detector.analyze(clinical) == []


@pytest.mark.parametrize(
    "text,name,retained",
    [
        (
            "Patient: Alex Morgan reports cough; take 500 mg twice daily.",
            "Alex Morgan",
            "reports cough; take 500 mg twice daily.",
        ),
        (
            "Name: Jordan Lee, BP 120/80, HR 72, SpO2 98%",
            "Jordan Lee",
            "BP 120/80, HR 72, SpO2 98%",
        ),
        (
            "Patient name Alex Morgan BP: 120/80 Dose: 500 mg",
            "Alex Morgan",
            "BP: 120/80 Dose: 500 mg",
        ),
        (
            "Patient: Sara Lee; Medication: Amoxicillin 500 mg twice daily.",
            "Sara Lee",
            "Medication: Amoxicillin 500 mg twice daily.",
        ),
        (
            "Patient name: Mira Patel\nMira Patel takes Prednisone 25 mg after meals.",
            "Mira Patel",
            "takes Prednisone 25 mg after meals.",
        ),
    ],
)
def test_inline_phi_preserves_clinical_clause(detector, text, name, retained):
    output = masked_text(text, detector.analyze(text))
    assert name not in output
    assert retained in output


def test_patient_label_is_not_always_a_name(detector):
    text = "Patient: reports mild cough."
    assert detector.analyze(text) == []


def test_street_cannot_cross_ocr_lines(detector):
    text = "Age: 47\nMelformin 250 mg - After meals\nDr. F. Gomez"
    assert detector.analyze(text) == []


def test_single_name_and_narrative_location_have_context(detector):
    text = "Mr. Aman\nPatient lives in Boston.\nAddress: 18 Cedar Lane\nSpringfield, IL 62704"
    output = masked_text(text, detector.analyze(text))
    for value in ("Aman", "Boston", "Springfield", "62704"):
        assert value not in output
