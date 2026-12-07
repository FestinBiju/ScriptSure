# PHI beta 2 implementation plan

Created: 2026-12-07. Branch: `codex/phi-beta-2`.
Baseline commit: `b2a1efeee49c0ee2681a5ce96ee39d9e08ef8677`.

## Objective and scope

Improve full-page patient-information masking while preserving clinical content,
using the existing PPOCR and TrOCR model families. Prioritize the user's observed
failures: handwriting omitted despite readable printed text, several uneven or
misaligned handwritten lines, and inconsistent PHI-versus-clinical classification.

This plan covers local backend processing, review UI integration, and reproducible
evaluation. Keep the existing image formats, FastAPI/Flutter stack, batch processing,
manual masks, and exports. New OCR model families, cloud recognition, deployment,
and model fine-tuning are outside the initial implementation. Fine-tuning is a later
decision if correctly segmented crops still fail and sufficient labeled data exists.

Planning setup is complete. The first experimental implementation is active behind
`OCR_PIPELINE=beta`; `legacy` remains the default. Implementation and real-data
validation have separate gates. The complete planned architecture is not finished.

## Known starting constraints

- `ocr.py` performs one detection pass with a 1,600-pixel detector side limit;
  detection and recognition are already separated and unreadable boxes retained.
- `handwriting.py` rectifies detector quadrilaterals but does not reconstruct
  irregular lines. Inferred fields without a detected line are skipped by routing.
  Routing and acceptance use uncalibrated confidence thresholds and a crop cap.
- `context.py`, `layout.py`, and `phi.py` already provide spatial rules, role guards,
  and line-based NER. Strengthen these rather than claiming layout is wholly absent.
- `pipeline.py` unions original and revised masks and preserves uncertain detections;
  accepted TrOCR crops can become coarse geometric mask units.
- The November 4 report validated cached TrOCR small, not the default base checkpoint.
  Confirm the actual available checkpoint and pin it for comparisons.
- The local ten-page/four-patient dataset has 53 region annotations, no reference
  OCR transcripts, and no recorded independent human adjudication. Its date-masking
  policy differs from the application's date-retaining default. Its existing split
  is not enough to establish generalization across institutions or writing styles.

## Intended data flow

```mermaid
flowchart TD
    A[Original oriented page] --> B[Derived normalized views and transform ledger]
    B --> C[PPOCR page pass plus overlapping tiles]
    C --> D[Reconciled regions and local writing blocks]
    D --> E[Line segmentation hypotheses]
    E --> F[PPOCR and TrOCR candidate readings]
    F --> G[Block reading order and field relationships]
    G --> H[PHI type and occurrence-specific role decisions]
    H --> I[Source-coordinate mask plan]
    I --> J[Opaque image and focused review]
    D --> K[Coverage and uncertainty audit]
    H --> K
    K --> L[Bounded retry of the failing stage]
    L --> D
```

Initial printed anchors may help grouping; the graph can be refined after reading.
Keep alternate hypotheses separate so uncertain grouping does not become a permanent
reading order or an oversized mask. The audit is evidence of unresolved coverage,
not a guarantee that all text or PHI has been found.

## Internal contracts and module boundaries

Names below are proposed; adjust to the existing code without changing the invariants.
Prefer typed records and focused modules over a generic graph framework.

| Record | Required information |
| --- | --- |
| Page/view | Source dimensions; working-image dimensions; invertible transforms; quality flags; policy/config versions |
| Region | Stable ID; source polygon; detection provenance; tile/parent IDs; raw detection score; coverage state |
| Line hypothesis | Region/block IDs; baseline/orientation; source polygon; crop transform; alternative-group ID; segmentation evidence |
| Reading candidate | Line/hypothesis ID; engine and checkpoint; crop variant; text; raw score; truncation; acceptance/rejection evidence |
| Document relationships | Block membership; local reading order; label/value and continuation edges; candidate roles with supporting/conflicting evidence |
| PHI decision | Occurrence ID; type and role; referenced candidate spans/regions; policy; accepted/uncertain/rejected state; rationale |
| Mask/review item | Source geometry; scope; committed/proposed state; reason; unresolved boundary or overlap; linked region IDs |
| Run manifest | Code/checkpoint revisions; effective settings and budgets; policy; input/split IDs; timings; stage failures; processed/omitted counts |

Suggested modules: `geometry.py`, `detection.py`, `segmentation.py`,
`document_structure.py`, `recognition_candidates.py`, and `quality.py` under
`backend/app/`. Retain `ocr.py` and `handwriting.py` as model adapters, `phi.py` for
entity evidence, and `pipeline.py` for orchestration. Add only modules with actual
responsibilities; these names do not require empty scaffolds.

## Milestones

### M0 — Planning setup

- [x] Create and switch to `codex/phi-beta-2` from the current split implementation.
- [x] Create root `AGENTS.md`, `skills.md`, this plan, and a repository `SKILL.md`.
- [x] Validate instruction links, skill format, branch, and whitespace.

### M1 — Freeze the baseline and establish evaluation contracts

Depends on M0. This is the first implementation milestone.

- [x] Run current backend checks and real-model smoke/evaluation with the actual
  available, pinned checkpoint. Record environment failures separately.
- [x] Save a frozen baseline/configuration under `.runtime/phi-beta-2/`; preserve
  the baseline commit and outputs so later comparisons do not depend on changed code.
- [x] Add an evaluation schema for independently annotated line polygons,
  transcriptions, PHI occurrences/roles, preservation areas, and ignore regions.
  Keep original region labels immutable and derive explicit evaluation-policy views.
- [x] Add the three diagnostic substitutions: reference line crops, reference text
  with spatial links, and reference PHI regions/spans. Support missing annotations
  explicitly rather than fabricating ground truth.
- [x] Add fictional fixtures for geometry/contracts and inventory representative
  local full-page failures. Distinguish real handwriting from script-font fixtures.
- [ ] Define patient-disjoint development/validation/test manifests; also separate
  writers/templates/institutions where metadata permits. Record missing metadata
  and prior development exposure. Never select thresholds on the frozen test set.
- [ ] Record the initial error breakdown and baseline latency/memory on this hardware.

Acceptance: reproducible baseline plus an executable measurement harness, explicit
policy profiles, documented annotation gaps, and no accuracy claim based on synthetic
fonts or unreviewed OCR-generated labels. Missing independent data does not block M2–M7.

### M2 — Geometry and evidence contracts

Depends on M1's evaluation schema; data collection may continue independently.

- [ ] Introduce typed records for regions, transforms, hypotheses, candidates,
  decisions, and review reasons while preserving the current API contract.
- [x] Implement crop/tile/rotation transforms and safe source-coordinate validation.
- [x] Add a reversible internal legacy/beta pipeline selector and stage diagnostics;
  keep the legacy default until beta promotion gates pass.
- [x] Separate proposed mask evidence from committed masks without weakening legacy
  mask union. Keep original image pixels as the only export rendering source.

Acceptance: source-coordinate round trips within one pixel on deterministic fixtures,
no invalid masks, and unchanged legacy behavior with the selector disabled.

### M3 — Recover full-page handwriting detection

Depends on M2.

- [x] Implement whole-page plus overlapping tiled PPOCR detection, with original
  resolution crops and explicit configurable tile/pixel budgets.
- [ ] Reconcile duplicates and tile-edge fragments without joining adjacent lines.
- [x] Retain empty recognitions and expose ink-bearing regions not covered by
  detections as uncertainty candidates. Exclude obvious rules/noise where supported.
- [x] Retry detection locally for justified gaps, including inferred patient fields;
  do not require an existing recognized line to enter the recovery path.
- [ ] Add regressions for small writing, tile seams, page edges, rotated views,
  faint ink, duplicate detections, stamps, and detector failures.

Acceptance: recover designated missed-region fixtures; document real-page detection
recall and false-positive changes; preserve transform correctness; budget exhaustion
lists omitted coverage instead of silently truncating the document.

### M4 — Reconstruct irregular handwritten lines

Depends on M3.

- [ ] Group local writing blocks using geometry and available anchor evidence.
- [x] Join same-line fragments using local baseline and spacing evidence; split
  multiline regions using detector and ink evidence together.
- [x] Rectify individual lines and retain ascenders/descenders through bounded padding.
- [ ] Retain bounded alternatives for touching, slanted, or uncertain lines. Never
  assume a global deskew or a horizontal projection solves every handwritten block.
- [ ] Test uneven baselines, indentation, changing slope, wrapped fields, adjacent
  columns, touching strokes, underlines, and mixed printed/handwritten regions.

Acceptance: known merged/split-line fixtures are corrected without clipping annotated
ink; line coverage/split/merge errors are reported on real full pages; every TrOCR
input has a line hypothesis and a valid source transform.

### M5 — Resolve recognition candidates

Depends on M4.

- [ ] Keep PPOCR and TrOCR candidates with model/variant provenance; route sensitive
  and segmentation-uncertain crops even when PPOCR confidence is high.
- [x] Add bounded original/padded/contrast variants only when useful; keep default
  preprocessing for paired baseline comparisons and evaluate each change separately.
- [ ] Complete deterministic candidate assessment using agreement, crop stability,
  truncation, repetition, format evidence, and preservation of numbers/units.
- [x] Keep unknown/ambiguous readings reviewable. Do not splice candidates, average
  incompatible raw confidences, or normalize unfamiliar names into familiar names.
- [ ] Calibrate only if enough independent labeled validation crops exist; otherwise
  retain explicitly heuristic evidence tiers and record calibration as deferred.

Acceptance: measure CER/WER and field exact-match on annotated handwriting, including
confidently wrong first readings and rejected changes. A gain in transcription must
not introduce numeric/identifier corruption or invalidate mask geometry.

### M6 — Contextual PHI and patient/provider roles

Depends on M2 and M5; pure relationship fixtures can be developed earlier.

- [ ] Build block-local reading order, label/value associations, and multi-line field
  continuation with column and clinical-boundary constraints.
- [ ] Combine existing NER/pattern evidence with relationships and occurrence-specific
  roles. Keep both supporting and conflicting evidence rather than blanket exemptions.
- [ ] Support unreadable patient fields, wrapped names/addresses, relatives, repeated
  patient mentions, provider contact blocks, and patient names containing doctor titles.
- [ ] Test shared patient/provider names, names within clinical narrative, medication
  names misread as people, patient IDs versus measurements, and unlabelled writing.
- [ ] Centralize the current masking policy and explicit evaluation profiles without
  silently changing the user-visible date default or broadening provider exclusions.

Acceptance: paired role/PHI precision and recall, including uncertainty counts, improve
on designated failure cases; preserve existing patient/provider/date regressions;
ambiguous spatial proximity alone cannot establish a sensitive or protected role.

### M7 — Precise masks, bounded recovery, and review integration

Depends on M3–M6.

- [ ] Use verified geometry for selected spans; locally re-detect mixed PHI/clinical
  lines when valid word alignment is unavailable. Keep conservative fallback explicit.
- [ ] Bound field masks using detected neighbors/columns and preserve committed masks
  across re-reading and inference failures. Report overlapping sensitive/clinical ink.
- [ ] Implement stage-specific retries with per-page tile/crop/time/attempt budgets,
  deduplication, no-progress detection, and an explicit terminal unresolved state.
- [x] Add region-linked review reasons and coverage counts to the API without removing
  current fields. Keep unreadable/no-text/partial-processing outputs as needs-review.
- [x] Update Flutter to focus review on missed/uncertain regions, competing readings,
  role ambiguity, and broad masks. Preserve manual masks, batch handling, and exports.
- [ ] Verify opaque PNG/ZIP pixels, unchanged preservation regions, neutral filenames,
  metadata handling, and failure fallback end to end.

Acceptance: retries terminate and cannot lose committed masks; unresolved areas appear
in review; API/frontend checks pass; manual masks survive export; clinical ink loss
and PHI leakage are scored independently on the same full-page outputs.

### M8 — Paired evaluation and beta completion

Depends on M1–M7, plus adequate independent evaluation annotations.

- [ ] Run paired legacy/beta evaluation under identical policy/checkpoints/hardware.
  Ablate tiling, line reconstruction, candidate resolution, and role context to identify
  which changes help; do not attribute a checkpoint change to architecture.
- [ ] Review representative full-page output and all newly introduced misses or
  excessive masks. Record results by layout, writing quality, and PHI category.
- [ ] Run required backend, real-model, API, frontend, and export checks; measure cold
  and warm latency, p50/p95, maximum memory, processed coverage, and budget failures.
- [ ] Satisfy the release gates below, then promote the beta selector/default and
  rerun affected integration checks. Retain a documented rollback path.
- [ ] Update README/config/API documentation and write an aggregate validation report
  with remaining limitations and local evidence references. Mark the plan accurately.

Acceptance: all functional and data gates below pass. If engineering is finished but
independent data is insufficient, report "implementation complete; validation open"
and retain the legacy default. Do not describe that state as a completed accuracy gain.

## Metrics and release gates

### First implementation checkpoint — 2026-12-07

Implemented modules: `geometry.py`, `evaluation.py`, `detection.py`,
`segmentation.py`, and `document_structure.py`. The existing OCR adapters now expose
detection-only and supplied-polygon recognition. Pipeline integration retains the
first-pass masks and falls back to them if page recovery fails. The new evaluator
stores model/source fingerprints and local evidence; private inputs remain ignored.

The checked M4 items cover separated ink bands and nearby fragments, not a general
solution for curved/touching writing. M5 currently uses original and padded crop
variants, agreement/repetition/truncation checks, and exact existing numeric-token
preservation. Comprehensive unit and identifier-format guards, contrast variants,
and calibration remain open.
New name hypotheses with uncertain roles are review proposals; established first-pass
sensitivity remains protected. The 0.8 label-support threshold is a heuristic, not
a calibrated probability. Full block reconstruction, candidate provenance contracts,
reliable word alignment for changed mixed lines, and stage ablations remain open.

The real-data development corpus contains ten previously reviewed pages. Its former
test pages are explicitly marked development-exposed in the derived manifest. No
independent validation/test partition or reference handwriting transcripts are
available. The three reference-input diagnostics have been exercised with fictional
annotations; the CLI explicitly restricts them to the legacy downstream path.

Initial verification: 174 backend tests and Ruff pass; Flutter analysis, 11 tests,
and release web build pass. The latest beta smoke test passes and all 12 readable
legacy image-regression cases pass; the known unreadable case remains unsuccessful.
The [checkpoint report](phi-beta-2-checkpoint-2026-12-07.md) records paired full-page
measurements: 33,026 to 27,933 exposed annotated PHI pixels, 28 to 27 incomplete
fields out of 30, and unchanged preservation damage at 46,474 pixels. The release
gates remain unmet; all ten outputs still require review.

Freeze metric definitions, corpus manifests, and acceptance rules before evaluating
the beta on held-out data. Report paired per-page changes and aggregate denominators.

| Area | Required measurements and gate |
| --- | --- |
| Functional regressions | Existing relevant tests and annotated readable regression cases pass; documented unreadable cases remain failures/review cases, not successes |
| Detection/segmentation | Annotated handwriting coverage, line recall at declared match criteria, split/merge errors, and false detections; designated irregular-line cases recover without clipping |
| Recognition | CER, WER, field exact-match, numeric/identifier changes; separately report all eligible crops and the accepted subset, including unreadable/abstained outputs |
| PHI safety | Field miss/partial-mask counts, PHI occurrence precision/recall, and unmasked annotated sensitive ink divided by total evaluable sensitive ink |
| Clinical preservation | Changed annotated clinical/provider ink divided by evaluable preservation ink, plus per-page broad-mask counts and overlap-conflict counts |
| Completion | All input pages accounted for, including errors, zero-text pages, budget exhaustion, and unresolved regions; never score unprocessed pages as successful |
| Performance | Cold/warm time, p50/p95, memory, tile/crop/retry counts, and limit-hit frequency on documented hardware; agree a practical latency budget from the baseline before promotion |

For the paired target corpus, require fewer missed/partially masked PHI occurrences
and less unintended clinical ink masking when the baseline has those errors. A metric
already at zero must not regress. Report PHI-ink leakage as well as occurrence counts
so a tiny exposed fragment is not hidden by a large fully masked region. No designated
patient/provider/date or numeric-preservation regression may be accepted silently.
Review subgroup regressions even when aggregate results improve. If a tradeoff cannot
meet both objectives, keep the implementation experimental and document the decision
needed rather than quietly changing the acceptance rule.

For strict field completion, require all evaluable sensitive ink to be covered.
Report the legacy evaluator's 99.5% coverage threshold separately for continuity;
do not call its pass threshold proof of complete redaction. Ignore masks exclude
only predeclared uncertain annotations, with excluded area/count reported. Preserve
overlap-conflict cases in a separate visible stratum rather than removing them.

Use patient-level uncertainty estimates when sample size supports them. Ten pages
from four patients cannot establish consistent performance across arbitrary full
pages. Do not invent a target accuracy percentage or a statistically supported gain.

## Open decisions and non-blocking defaults

| Decision | Working default / next resolution |
| --- | --- |
| Dates | Preserve current application behavior; derive explicit policy-matched evaluation views. Ask only before a requested default policy change |
| Checkpoint | Retain PPOCR/TrOCR families; inventory installed models in M1 and pin the actual checkpoint/revision. Missing weights are a recorded limitation |
| Hardware and latency | CPU-compatible default; measure first. Expose budgets in configuration. GPU tuning is optional and separately evaluated |
| Missing gold transcriptions/roles | Build annotation contracts and fictional regression fixtures; obtain adjudicated real labels for final accuracy gates; never self-label the test set with OCR |
| Calibrated confidence / training | Begin with explicit evidence tiers. Calibration or fine-tuning requires appropriate held-out labels and separate experiments |

## Evidence ledger and handoff

| Date | Milestone | Evidence | Status |
| --- | --- | --- | --- |
| 2026-12-07 | M0 | Branch verified; skill-creator `quick_validate.py` passed; all four documents passed local-link, fenced-block, and whitespace checks | Planning setup complete; implementation not started |
| 2026-12-07 | M1 | Frozen source/checkpoint hashes and fresh 139-test baseline under `.runtime/phi-beta-2/baseline-20261207/`; corpus contracts and three diagnostic modes implemented | Engineering foundation verified; independent annotations/splits open |
| 2026-12-07 | M2–M7 | Experimental page recovery, line reconstruction, field evidence checks, crop variants, mask fallback, review API/UI; 174 backend and 11 Flutter tests pass | First implementation only; unchecked architecture items remain open |
| 2026-12-07 | M8 development checkpoint | Paired `legacy-final` / `beta-final` reports use matching source/model/corpus hashes; see [aggregate report](phi-beta-2-checkpoint-2026-12-07.md) for denominators, CPU latency/memory, and remaining errors | Limited development improvement; no promotion or generalization claim |

For subsequent entries record: code/config revision, command, result, dataset and
policy, checkpoint, hardware, artifact path, and any unresolved gate. Do not copy
patient text into this ledger.

**Next action:** implement block-local field relationships for wrapped addresses
and identifiers, then extend uncertain line hypotheses and candidate provenance.
Use the measured failures and preserve clinical boundaries. Keep beta opt-in until
the promotion gates pass. Continue
independent engineering while collecting adjudicated line transcriptions and a
fresh validation/test partition; do not tune on a claimed held-out test set.
