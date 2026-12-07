# PHI beta 2: first implementation checkpoint

Date: 2026-12-07. Branch: `codex/phi-beta-2`.

The experimental implementation improves annotated PHI coverage on two of ten
development pages without increasing measured preservation damage. It does not meet
the release gates. Most annotated sensitive fields remain incomplete, existing
clinical masking remains, and the full architecture is still under construction.
`legacy` stays the default; select `OCR_PIPELINE=beta` for local evaluation.

## Implemented behavior

- PPOCR detection-only and supplied-region reading interfaces; overlapping tiles,
  source transforms, duplicate checks, residual-ink proposals, and bounded local
  retries including inferred patient fields.
- Rectification, splitting of separated ink bands, and joining nearby fragments
  while retaining original geometry. This does not solve arbitrary curved or
  touching handwriting.
- Geometry-supported field continuation, evidence checks for new name hypotheses,
  and preservation of established sensitivity through reconstruction and failures.
- TrOCR checks for high-confidence patient fields and recovered writing, with
  bounded padded-crop agreement checks and preservation of existing numeric tokens.
  Full unit/identifier constraints and candidate contracts remain open.
- Region-linked review reasons, coverage/failure counts, and Flutter review
  highlights. Review highlights do not modify the exported image.
- A local evaluation schema and CLI, immutable corpus preparation, model/source
  hashes, policy matching, and three reference-input diagnostic modes.

## Paired development measurements

The corpus contains ten pages from four patient groups. These pages have been used
for development and lack independent adjudication and OCR transcription truth.
All pages are explicitly marked development-exposed. Original annotations were
retained; scoring uses an `application-preserve-dates` view. The annotations are
not exhaustive, so these measurements cannot establish full-page de-identification
or quantify every clinical-text error.

| Measurement | Legacy | Beta |
| --- | ---: | ---: |
| Pages with rendered output | 10/10 | 10/10 |
| Application status requiring review | 10/10 | 10/10 |
| Incomplete sensitive fields, strict coverage | 28/30 | 27/30 |
| Exposed annotated sensitive ink / 82,007 pixels | 33,026 | 27,933 |
| Changed annotated preservation ink / 616,485 pixels | 46,474 | 46,474 |
| Page recovery exceptions | Not applicable | 0 |
| Pages reaching a recovery budget | Not applicable | 9/10 |
| Per-page elapsed time, p50 | 9.40 s | 12.44 s |
| Per-page elapsed time, p95 | 13.46 s | 23.58 s |
| Model initialization time | 6.55 s | 6.53 s |
| Peak process working set | 1,110,851,584 bytes | 1,192,046,592 bytes |

Ink means source RGB mean intensity below 170. Sensitive ink is covered only when
the rendered pixel is opaque black. A field is strictly complete only when all its
evaluable ink is covered; the older regression suite's 99.5% threshold is separate.
Preservation damage counts changed source ink within annotated preservation areas,
including dates retained under the application policy. There are zero ignored
pixels and zero sensitive/preservation overlap pixels in this evaluation view.

Paired changes are localized: `doc_006` loses 1,403 exposed pixels and one incomplete
field; `doc_009` loses 3,690 exposed pixels. Other pages have unchanged annotated
leakage. No page has increased annotated preservation damage. The 5,093-pixel
reduction is 15.4% of the baseline's exposed annotated ink, not a general accuracy
gain. These pages provide no defensible CER/WER or held-out role-accuracy estimate.

All ten images fit within the configured 1,280-pixel tile threshold, so this corpus
does not exercise the tiled path. Tile mapping and limits have functional fixtures;
larger real-page validation remains open. Local retries reached the eight-attempt
limit on nine pages. Beta emits 12–64 review areas per page: reducing unnecessary
review and separating writing from show-through/rules remain priorities.

Timings are one sequential run per configuration on an AMD Ryzen AI 9 HX 370,
12 cores/24 logical processors, approximately 32 GB RAM, Windows, CPU inference,
and four PPOCR threads. Per-page timings include evaluation overhead with loaded
models; they are not a repeated cold/warm performance benchmark or a service SLA.
The detection time budget is cooperative between calls, not a hard pipeline deadline.

## Reproducibility and verification

Both runs use identical corpus, image, source-code, and model fingerprints, verified
by comparison of their reports. The runs identify planning commit `18ff668` plus
the dirty implementation tree; source hashes identify the implementation actually
measured. Local reports retain complete settings and checkpoint fingerprints.

Checkpoints: `PP-OCRv6_det_small.onnx`, `PP-OCRv6_rec_small.onnx`, the existing
orientation classifier, and cached `trocr-small-handwritten`. The TrOCR weight
SHA-256 is `1b83102cbc1520dee1c3937ac334da83da18cf4683d46ebd1bd4e93ebe584dd7`.
Runtime packages: RapidOCR 3.10.0, Torch 2.15.0+cpu, Transformers 4.57.6,
SentencePiece 0.2.2, Python 3.11. The Transformers loader reports newly initialized
pooler parameters in both runs; this warning is retained in the local run output.

Local evidence, ignored by Git:

- `.runtime/phi-beta-2/baseline-20261207/`: frozen original source, hashes, and checks.
- `.runtime/phi-beta-2/development-corpus.json`: policy-matched development manifest.
- `.runtime/phi-beta-2/development-corpus-v2.json`: corrected role metadata for
  subsequent work; `.runtime/phi-beta-2/role-metadata-rescore.json` verifies unchanged
  measurements on both sets of rendered outputs.
- `.runtime/phi-beta-2/legacy-final/development/report.json`: paired legacy report.
- `.runtime/phi-beta-2/beta-final/development/report.json`: paired beta report and
  neighboring PNG outputs.
- `.runtime/phi-beta-2/beta-final/regression/metrics.json`: image regression results.

The original corpus importer classified every preservation region as a provider.
It now retains explicit supported roles and marks other source tags unknown,
including form titles, clinical-area tags, and background objects. Original source
annotations and paired manifests remain unchanged. Re-scoring all twenty outputs
against the corrected view gives identical pixel/field measurements. Neither view
is suitable for a role-accuracy claim without independently adjudicated labels.

Commands are documented in [skills.md](../skills.md). Verified checks: 174 backend
tests and Ruff; Flutter analysis, 11 tests, and release web build. Backend coverage
includes malformed OCR geometry, failed readers, missing text, preserved baseline
masks, budget exhaustion, nearby date boundaries, contextual names, numeric changes,
and flattened API pixels. The UI test verifies that navigating review highlights
does not change image bytes or manual-mask counts.

The final real-model image regression run passes all 12 readable cases; the known
unreadable photo remains unsuccessful. This suite combines public images and
controlled fixtures, including script fonts, and is not a handwriting benchmark.
The beta smoke run also passed twice with the same seven PHI items and 14 masks.

Representative full-page outputs `doc_006`, `doc_008`, and `doc_010` were inspected
locally. They still show partly exposed identifiers/addresses and broad masks over
clinical content. The aggregate preservation score covers only its annotated areas;
unchanged totals do not imply that every clinical pixel is preserved.

## Next implementation priorities

1. Build block-local field relationships for wrapped addresses and identifiers,
   preserving clinical boundaries and occurrence-specific roles. Address the existing
   overmasking only with evidence that changing commitments is safe.
2. Extend line reconstruction to uneven/touching writing with bounded alternatives;
   capture candidate and crop provenance for targeted diagnostics and ablations.
3. Add unit/identifier guards, reliable localization in mixed lines, and stage-specific
   retry/no-progress reporting. Reduce duplicate or unhelpful review regions.
4. Evaluate larger original-resolution pages and obtain independently reviewed line
   transcriptions and a fresh patient-disjoint validation/test partition. Do not
   claim the current development set is held out.

The [build plan](phi-beta-2-plan.md) remains the authoritative completion checklist.
