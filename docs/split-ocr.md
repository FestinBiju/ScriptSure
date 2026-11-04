# PP-OCRv6 + TrOCR split

This branch separates text detection, printed-text recognition, handwriting
recognition and PHI masking. All inference stays local after model downloads.

```mermaid
flowchart TD
    A[Validated oriented image] --> B[PP-OCRv6 text detection]
    B --> C[PP-OCRv6 first reading and word coordinates]
    B --> D[Retain unreadable detected boxes]
    C --> E[Printed labels and form-layout rules]
    D --> E
    C --> F[Initial PHI analysis]
    E --> G[Select single-line handwriting crops]
    C --> G
    G --> H[Local TrOCR recognition]
    H --> I[Reviewed transcription and second PHI analysis]
    E --> J[Union opaque masks]
    F --> J
    I --> J
    J --> K[Flattened PNG and reviewable text]
```

PP-OCRv6 detects text geometry; it does not understand which text is PHI.
The PHI layer combines spaCy, field labels, patient/provider context and
deterministic geometry. Layout is not a learned document-layout model.

## Geometry and masking

The combined RapidOCR API filters out empty recognitions. `LocalOCR` instead
runs detection first and recognition on the retained crops. Word boxes are
mapped one row at a time, preventing an empty row from shifting another row's
coordinates. All detector boxes are validated before cropping.

`layout.py` handles inline values, separate values to the right of a label and
values directly below a label, and short address continuations in the same
column. Other labels, clinical headings, provider blocks
and distant columns stop association. Name, address/location, phone, SSN and
patient-ID labels confer sensitivity even if the value is misspelled or contains
no digits. An unreadable detected value receives an opaque field mask. A label
with no detected value receives a bounded same-row possible-value mask. This
can mask blank space and requires boundary review. It does not invent a patient
value or a text span for undetected ink.

The original and revised PHI plans are both rendered into one mask. TrOCR never
determines coordinates or distributes words across guessed character widths.
An accepted crop is represented as one geometric unit. Original masks remain
in force when a reading changes or recognition fails.

The existing policy remains: retain dates, state/country-only locations,
explicit clinician contact information and clinical measurements. This remains
a selected masking policy rather than full de-identification.

## Recognition and review

Default routing checks patient-field crops below 0.98 PP-OCR confidence and
other lines below 0.90. These are handwriting candidates, not a reliable
printed/handwritten classification. `TROCR_ROUTE=all` reads all eligible
non-label lines, subject to `TROCR_MAX_LINES`. Patient fields take priority.
The line cap and inference failures produce document warnings.

TrOCR uses deterministic generation, batches of two RGB crops and a maximum of
96 new tokens. Its confidence is the geometric mean of generated non-special
token probabilities. A changed reading requires at least 0.85 confidence and
PP-OCR confidence below 0.94. Those thresholds are conservative heuristics,
not calibrated correctness probabilities. Crops containing recognized dates, printed labels,
truncated generations and obvious repetition have additional guards. Accepted
and rejected alternatives remain in `handwriting_reviews` for human review.
General clinical rewrites also require similarity to the first reading and
preservation of recognized numeric observations and doses, to reject fluent
but unrelated model hallucinations.

The default is Microsoft's English IAM-trained base handwritten model. Its
single-text-line input requirement is why detection crops precede recognition.
It is not specifically trained on doctors' notes or medical abbreviations.
Weights are cached in `OCR_MODEL_DIR/trocr`, loaded before readiness, and reused
behind an inference lock. Document images and transcriptions are never sent to
Hugging Face. `TROCR_MODEL` can name a compatible checkpoint or local directory;
`TROCR_REVISION` can pin a model commit.

Sources: [TrOCR model card](https://huggingface.co/microsoft/trocr-base-handwritten),
[Transformers TrOCR API](https://huggingface.co/docs/transformers/en/model_doc/trocr),
[RapidOCR implementation](https://github.com/RapidAI/RapidOCR/blob/main/python/rapidocr/main.py).

## Validation

`backend/tests/test_split_ocr.py` exercises unreadable and undetected patient
values, label/value geometry, neighboring dates and fields, provider exclusions,
state retention, TrOCR edits, preserved masks, failure fallback and line limits.
Existing API, role, date and pixel-boundary regressions remain required.

The real-model smoke and annotated-image evaluation use the existing scripts:

```powershell
cd backend
uv sync --frozen
uv run pytest -q
uv run ruff check app tests
uv run python ../scripts/smoke_test.py
uv run python ../scripts/evaluate_handwriting.py
```

To evaluate a cached alternative checkpoint, both scripts accept
`--trocr-model <checkpoint-or-directory>`. Install its tokenizer dependencies if
needed (TrOCR small uses `sentencepiece`). The annotated evaluator also accepts
`--no-handwriting` and `--output <directory>` for separate comparison runs.

The annotated set checks specified image regions and clinical preservation. It
does not establish an overall PHI recall rate or doctor-handwriting accuracy.
Accuracy claims require paired first-pass/split transcriptions on independently
annotated examples representative of the intended documents.

### Recorded checks — November 4, 2026

- Backend: 139 tests passed, including 30 split/layout regressions.
- Ruff: application, tests and both evaluation scripts passed.
- Flutter: analysis, 10 tests and release web build passed.
- Real PP-OCRv6 + TrOCR small smoke test passed on the fictional example.
- Annotated real-model run: all 12 readable images passed, including 40 PHI
  coverage checks and 61 clinical/provider/date preservation checks. The known
  unreadable photo remained `needs_review` and was not counted as a success.

The real-model checks used the already-cached `trocr-small-handwritten`
checkpoint with PyTorch 2.15.0 CPU and Transformers 4.57.6. The default
`microsoft/trocr-base-handwritten` checkpoint could not be downloaded because
the host could not connect to Hugging Face. Its inference and accuracy are not
claimed as verified by these results. Full reports and rendered outputs remain
in ignored `.runtime/evaluation/split-small/` and `.runtime/smoke-report.json`.

These checks demonstrate integration, conservative fallback and preservation on
the annotated set. They do not demonstrate an improvement in transcription
accuracy over the previous ensemble.
