# Handwriting refinement and retained dates — 23 October 2026

The revised policy masks patient names, addresses, phone numbers, SSNs and labelled patient identifiers. All dates, including DOB, remain visible. Doctor details and clinical content retain the existing role/context protections. Dates can still be identifying information under [HIPAA Safe Harbor](https://www.hhs.gov/hipaa/for-professionals/special-topics/de-identification/index.html); this is the user's chosen masking policy, not a claim of full de-identification.

## Recognition changes

The base PP-OCRv6 small pass finds text and word coordinates. A second pass selects uncertain name spans and suspect date fields, excluding provider fields and crops that cannot be aligned without consuming adjacent text. It processes at most eight fields with the base recognizer, PP-OCRv6 medium and PP-OCRv5 English mobile. Raw, padded, thresholded and line-cleaned crop variants improve the chance of reading strokes crossing form underlines. All inference stays local on CPU; the extra recognizers are cached. [RapidOCR documents these model choices](https://rapidai.github.io/RapidOCRDocs/main/en/model_list/) and its [recognition and word-coordinate APIs](https://rapidai.github.io/RapidOCRDocs/main/en/install_usage/rapidocr/usage/).

Variants from one model count as one reader. Automatic replacements require agreement from at least two distinct models and confidence checks. Date separator repairs must yield one valid calendar interpretation, retain component order and preserve a readable original year. The current repair parser supports numeric dates ending in a four-digit year; ambiguous and unsupported forms are not guessed. Agreement is not proof of correct spelling: the UI exposes original, selected and alternative readings for review.

Image masks are rendered from the original detected spans before any transcription edits. Accepted text edits rebase text-entity offsets but never shrink or move image masks. If crop inference fails, the first transcription and already-rendered masks are returned with a warning. The added models are loaded at startup; `OCR_REFINE_HANDWRITING=0` disables the second pass if the added memory or latency is unsuitable.

## Supplied certificate

The image was processed through the local REST API and the rebuilt Flutter interface. The patient spelling supplied by the user was used only as the comparison reference in an ignored local verification script, never as an OCR replacement or application rule. The private image and its extracted text are not included in source files.

| Check | Observed result |
| --- | --- |
| First-name character errors against the confirmed spelling | 4 before → 2 after; still not exact |
| Surname | Correct before and after |
| Certificate and treatment dates | Both correctly transcribed after refinement; inferred separators explicitly flagged |
| First-name annotated ink | 898/898 pixels masked |
| Surname annotated ink | 584/584 pixels masked |
| Dates, doctor stamp and clinical advice | Pixel-identical to source |
| Every pixel outside the two name-mask bounding areas | Unchanged |
| Masked entity categories | Two `NAME` spans; no `DATE` masks |
| Recorded API processing time after initialization | 4.189 seconds on this machine |
| Response | `needs_review`, `Cache-Control: no-store` |

The name annotations use exclusive-right/bottom rectangles selected independently of OCR. They differ from the broader boundary/underline-inclusive annotations in the earlier report; counts should not be compared as an accuracy trend. The full-image comparison additionally checks every pixel outside the two name-mask areas. The previous base-only certificate measurement was 1.687 seconds, so the improvement has a CPU latency cost; these individual timings are not a throughput benchmark.

The browser test confirms the upload/process flow, two patient-name masks and the expandable handwriting review panel. The displayed name remains a suggestion with alternatives, while date rows explicitly say they are kept visible.

## Regression checks

- 109 backend tests pass, including model-agreement requirements, calendar validation, ambiguous separator rejection, readable-year preservation, offset rebasing, inference failure fallback, mask independence and date retention beside names/clinical measurements. Ruff passes.
- Four Flutter tests pass. Static analysis and the release web build pass.
- The real-model smoke test passes twice on the fictional fixture, including date/clinical/state preservation; recorded processing times were 2.353 and 1.599 seconds after initialization.
- The live API image suite contains 13 images, including real public handwritten/mixed documents and controlled printed/script-font fixtures. Twelve readable images pass all 40 annotated sensitive-region checks with 100% dark-ink coverage and all 61 clinical/provider/date checks with zero changed pixels.
- Dates from the previous suite were moved to preservation checks, not removed from evaluation. The tiny unreadable photo remains a failed masking case with a review warning, not a success.

Run `backend/.venv/Scripts/python.exe scripts/evaluate_handwriting.py --api http://127.0.0.1:8000` from the repository root. Source references and hashes are recorded in `scripts/evaluation_cases.json`; controlled fixtures are generated by the evaluator. Results are saved under ignored `.runtime/evaluation/api/`. The private comparison and output remain under ignored `.runtime/patient-only/`.

## Limits

The first-name transcription is closer but still incorrect. The supplied document was used during development, so its result is not held-out accuracy evidence. The image suite measures specified masking/preservation regions, not general transcription accuracy. Unlabelled names, unusually confident OCR errors, faint writing, unfamiliar layouts and unrecognized date spans can still fail. The existing whole-line fallback can cover adjacent content when word alignment is unavailable; the app warns when that happens. Review the output and use manual masks where needed.
