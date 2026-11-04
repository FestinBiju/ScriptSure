# Handwriting and clinical-text preservation check

Historical report: the later [handwriting refinement update](handwriting-refinement-2026-10-23.md) adds crop re-reading and retains dates under the revised policy. Date-masking counts below describe the original behavior.

Tested on 23 October 2026 using the real PP-OCRv6 small model, the local REST API, and the Flutter browser interface.

**Result: 10 readable test images passed the annotated masking checks after fixes. One low-resolution photo remained unreadable and unmasked. This is a small regression set, not proof of reliable de-identification on arbitrary handwriting.**

## What was tested

| Sample | Origin | Patient PHI regions covered | Clinical regions unchanged | API processing time |
| --- | --- | ---: | ---: | ---: |
| Handwritten prescription on a printed form | Public photograph; real handwriting | 2/2 | 1/1 | 685 ms |
| Laboratory table with handwritten results | Public scan; real handwriting | 1/1 | 1/1 | 1,265 ms |
| Cursive prescription 006 | External synthetic font image | 2/2 | 1/1 | 312 ms |
| Cursive prescription 025 | External synthetic font image | 2/2 | 1/1 | 253 ms |
| Cursive prescription 027 | External synthetic font image | 2/2 | 1/1 | 278 ms |
| Handwritten medication crop 1 | Public real handwriting; no PHI | Not applicable | 1/1 | 41 ms |
| Handwritten medication crop 2 | Public real handwriting; no PHI | Not applicable | 1/1 | 21 ms |
| Printed inline fields | Controlled fictional fixture | 9/9 | 8/8 | 649 ms |
| Mixed printed/script inline fields | Controlled fictional fixture | 9/9 | 8/8 | 548 ms |
| Script inline fields | Controlled fictional fixture | 9/9 | 8/8 | 558 ms |
| Very small prescription photograph | Public 286 × 176 image | **Unverified: no text detected** | Not scored | 14 ms |

The two real full-page documents exercise a handwritten patient name/date and a printed patient name beside handwritten laboratory results. The prescription has non-English letterhead/footer; its scored patient and clinical content is English. The laboratory source already contains some blacked-out fields; only the remaining visible patient name was scored. Record numbers are outside the application's requested four categories and were not scored.

The controlled fixtures cover patient, relative and employer names; street, city and ZIP; dates; and phone numbers. Clinical clauses share lines with PHI. Drug names, doses, instructions, vitals, laboratory ranges, a standalone year and a state name must remain visible. Fonts are explicitly labelled synthetic, not presented as genuine handwriting.

## How the checks work

Public-sample regions were annotated by looking at the original image, independently of the OCR output. Synthetic regions come from the image-drawing coordinates. The evaluator compares the decoded source with the exported PNG:

- **PHI:** source pixels darker than grayscale 170 inside each annotated identifier region must become solid black. The acceptance threshold is 99.5%; the final run covered **100% of these pixels in all 36 annotated PHI regions**.
- **Clinical preservation:** **all 31 annotated clinical/non-PHI regions had zero changed pixels**. Checks include the large clinical body/table of each real document, not just a few OCR-recognized words. Adjacent punctuation is excluded from controlled clinical boxes because it can belong to the same OCR word as an identifier.
- **Unreadable input:** the small photograph returns `needs_review` with a no-readable-text warning. This warning is **not counted as successful masking**; the image still needs manual masks or a clearer scan.

Pixel checks are stronger than searching the masked transcript, but they only cover the annotated regions. They do not establish full-document PHI recall, or correctness of the extracted clinical transcription.

## Failures found and fixed

1. The street-address expression crossed OCR line breaks, treating medication instructions ending near a physician's `Dr.` prefix as an address. Address matching now stays on one line and excludes dose-like spans.
2. General-purpose NER classified laboratory headings and an OCR-corrupted dosing instruction as names. Clinical headings/dose context now constrain NER; single-token names and locations require supporting context. Explicit fields and repeated known patient identifiers remain eligible.
3. Concatenated laboratory results and decimal reference ranges were mistaken for phones/dates. Phone layout checks and numeric-date boundaries now reject those observed false positives.
4. Inline name fields could consume a following clinical clause. Name spans now stop at clinical clauses/labels.
5. A handwritten date's leading stroke remained outside its word mask: baseline annotated ink coverage was **97.90%**. Increased horizontal padding covers the stroke; neighboring-word constraints preserve adjacent clinical text.

Before these changes, the annotated clinical region was altered in the laboratory sheet and all three external synthetic prescriptions. All four now remain unchanged. The actual observed OCR transcripts and image-boundary failures have regression tests.

High OCR confidence did not imply a correct transcription. Successful automatic processing now consistently returns `needs_review`, with a short review message displayed in the existing UI.

## Integration and speed

- 55 backend tests pass; Ruff passes.
- All 11 images were processed through the live REST API, with the same pixel results as direct pipeline processing.
- A two-file REST batch containing both real full-page samples passed independently: **3 patient PHI regions and 2 clinical regions**, all passing. Response was HTTP 200 with `Cache-Control: no-store`.
- A three-file upload in Flutter completed, displayed masks and review warnings, and produced a ZIP whose image pixels were checked against the same annotations.
- Readable full-page samples took approximately **0.25–1.27 seconds** in the recorded API run on this machine (Ryzen AI 9 HX 370, 4 OCR threads). These are individual measurements after model initialization, not a throughput or latency guarantee.
- A separate five-image comparison with the medium model took approximately 0.64–3.84 seconds and still misread handwriting. The small model remains the default. Masking a region does not mean its OCR transcription is correct.

## Reproduce

From the repository root, after installing backend development dependencies:

```powershell
backend/.venv/Scripts/python.exe scripts/evaluate_handwriting.py
backend/.venv/Scripts/python.exe scripts/evaluate_handwriting.py --api http://127.0.0.1:8000
```

On other systems use `backend/.venv/bin/python`. `--model medium` can evaluate the larger local model. Each public input has a SHA-256 check; a changed dataset/image requires reviewing the annotations. Script-font rendering depends on the locally available font, which is why these generated cases are not a cross-platform benchmark.

Inputs, masked PNGs, raw local responses and metric reports are in ignored `.runtime/evaluation/`. The source manifest is `scripts/evaluation_cases.json`. No public patient images or raw OCR responses are added to version control. Baseline metrics captured before fixes are in `.runtime/evaluation/baseline/metrics.json`; final REST metrics are in `.runtime/evaluation/api/metrics.json`.

Sources: [public prescription and handwriting samples](https://github.com/Himanshus0/Smart-Prescription-OCR), [mixed laboratory dataset](https://huggingface.co/datasets/naazimsnh02/medocr-vision-dataset), [synthetic prescription dataset](https://huggingface.co/datasets/chinmays18/medical-prescription-dataset), and [synthetic-data provenance](https://github.com/JonSnow1807/Medical-Prescription-OCR).

## Remaining limits

This section records the initial evaluation. The subsequent [patient/provider correction](patient-provider-fix-2026-10-23.md) addresses explicit doctor/clinic roles, adds SSNs and patient IDs, and verifies the supplied mixed handwritten certificate.

Difficult cursive handwriting is still misread, and tiny/faint images can escape automatic masking entirely. These examples were used to diagnose and fix failures, so the resulting pass counts are regression results, not held-out accuracy. The test set is too small to establish a general PHI recall rate. Context constraints reduce false clinical masks but can miss unfamiliar, unlabeled single-word identifiers. Existing conservative matching can also mask clinic contact information. Incomplete word alignment still uses a whole-line mask and flags it for review; that fallback can cover clinical text. Visual review and manual correction remain necessary.
