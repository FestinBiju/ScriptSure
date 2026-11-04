# Patient/provider masking correction — 23 October 2026

Historical report: the later [handwriting refinement update](handwriting-refinement-2026-10-23.md) retains all dates under the user's revised policy and adds targeted transcription refinement. Date-masking results below describe the earlier policy.

The supplied mixed printed/handwritten certificate exposed a role error: the old output masked the doctor's seal while leaving the patient's handwritten name and dates visible. The correction uses patient-field layout and provider roles, without hardcoding this patient's name, the certificate template, or its coordinates into the application.

## Changes

- Name boxes beside printed labels such as `Mr./Mrs.` and `Patient name` are associated using their positions. This catches handwritten names whose OCR spelling is unfamiliar to the NER model.
- Explicit doctor fields, titles including `DR. (MRS.)`, and adjacent clinic contact blocks are retained. Propagation stops at patient fields, narrative boundaries and layout gaps. Patient fields take priority even when the patient has a `Dr.` title or shares the clinician's name.
- Digit strings in date fields remain sensitive when OCR mistakes handwritten separators for digits. The app masks the original span and does not invent a corrected transcription.
- SSNs and labelled patient identifiers (including MRN, UHID and patient ID) are supported and displayed with distinct labels. Height, weight, blood pressure, doses and durations remain visible.
- A padded date box can overlap a descending clinical stroke. Separate connected ink anchored to the neighbouring clinical line is preserved. Sensitive and unassigned components remain masked; a component joining sensitive ink is not restored. Masks are combined by union so a later mask cannot reveal an earlier redaction.

## Supplied certificate

Processed locally through the running REST API. No document was sent to an external model or service. The result contains four detected spans: two name fragments and two dates. The doctor's details are absent from the detected PHI list.

| Independent source annotation | Result |
| --- | --- |
| Patient name, first fragment | 970/970 annotated dark pixels masked |
| Patient name, second fragment | 652/652 annotated dark pixels masked |
| Certificate date | 810/810 annotated dark pixels masked |
| Treatment date | 1067/1067 annotated dark pixels masked |
| Doctor's signature and entire stamp | Pixel-identical to input |
| Fever text, handwritten advice/duration, patient-name label | Pixel-identical in annotated regions |
| Connected diagnosis/underline stroke, including descender | 1862 source ink pixels unchanged |

Patient regions were selected from the source image independently of OCR boxes. The treatment-date annotation excludes the clinical descender and the form underline beyond the date. The diagnosis check selects a source connected component from a manually located clinical pixel. These checks cover the specified regions; they are not proof that every identifier in an arbitrary image will be found.

Recorded processing time was **1.687 seconds** after model initialization on this machine. Output, raw OCR and local verification remain in ignored `.runtime/patient-only/`; the private source image is not included in the repository.

## Regression verification

- **88 backend tests pass**, including new patient/provider, SSN/ID, corrupted date, clinical measurement, overlapping ink and mask-union cases. Ruff passes.
- **3 Flutter tests pass**; analysis and the release web build pass. The rebuilt app and restarted backend are available at `http://127.0.0.1:8000`.
- The live REST evaluation now has **13 images**: the previous 11 cases plus two fictional patient/provider sheets in printed and mixed fonts. The added sheets include doctor names, credentials, address and phone; patient name, DOB, address, phone, SSN and MRN; height, weight, blood pressure, diagnosis, duration and medication.
- **12 readable images pass**: all **52 annotated patient PHI regions** have 100% dark-ink coverage, and all **49 annotated clinical/provider regions** have zero changed pixels.
- The existing tiny unreadable photo still produces a review warning and is **not counted as successful masking**.

Run `backend/.venv/Scripts/python.exe scripts/evaluate_handwriting.py --api http://127.0.0.1:8000` from the project root. Public source references and hashes remain in `scripts/evaluation_cases.json`. Synthetic fixtures derive their expected ink bounds from rendering, not from OCR. Results are in ignored `.runtime/evaluation/api/metrics.json`.

## Limits

Handwritten transcription is still imperfect on the supplied certificate even though the annotated sensitive regions are covered. Unlabelled names, ambiguous patient/provider roles, faint writing and connected strokes can still cause missed or excessive masks. Incomplete word alignment retains the conservative whole-line fallback. Automatic results continue to require review; the passing examples are regression cases, not a held-out accuracy benchmark or de-identification certification.
