# PHI beta 2: repository instructions

## Purpose and starting point

Build a more reliable full-page PHI masking pipeline using the existing PPOCR and
TrOCR model families. The user prioritizes both catching patient details and
preserving clinical text. The main reported failures are missed handwriting,
uneven handwriting spanning several lines, and confusion between PHI and ordinary
clinical information.

Work on `codex/phi-beta-2`, created from `codex/phi-mask-split-ocr` at
`b2a1efeee49c0ee2681a5ce96ee39d9e08ef8677`. This is the Git-safe name for the
user's requested "phi beta 2" branch. Check the active branch and working changes
before editing; preserve unrelated work. Do not move implementation to the old
branch or merge/publish it without a request.

## Read and maintain

1. Read [the build plan](docs/phi-beta-2-plan.md) for milestone status, dependencies,
   acceptance gates, and the next action.
2. Read [skills.md](skills.md), then the linked repository skill for the work at hand.
3. Read only the relevant implementation files and historical reports. Historical
   test counts and accuracy observations are not fresh verification.
4. During implementation, complete the next actionable milestone, verify it, and
   update its checklist and evidence before proceeding. Record the exact next
   action when stopping. Keep implementation status separate from real-data
   validation status; insufficient data must not be reported as success.

The current deliverable is the plan and build instructions. These documents guide
subsequent implementation; their presence does not mean the architecture is built.
For a request to implement or continue the beta, proceed through actionable work
without requesting approval again for routine local edits and checks. Data or
policy questions should not stop independent engineering work.

## Architectural invariants

- Preserve the original oriented image as the rendering source. Preprocessing,
  tiling, rectification, and line reconstruction operate on derived images with
  explicit transforms back to original coordinates.
- Preserve detected geometry even when recognition is empty. Detection confidence,
  recognition confidence, PHI evidence, and localization uncertainty are distinct.
- TrOCR consumes reconstructed single-line crops. A detector quadrilateral is not
  proof that the crop contains exactly one line. Do not feed whole-page or multiline
  blocks to the existing handwritten checkpoint.
- Use both page-level and local evidence. Do not reduce full-page handwriting
  recovery to lower OCR confidence thresholds or same-row label rules.
- Keep candidate readings and proposed masks separate from committed masks.
  Re-reading cannot remove a committed mask. Preserve the legacy mask union during
  migration; assess overmasking changes explicitly before changing commitments.
- Generated text never supplies coordinates. Do not interpolate word boxes from
  character counts, borrow incompatible alignment from another reading, or treat
  decoder attention as verified word geometry.
- Roles belong to occurrences in context. A title, matching name, or header position
  alone must not turn a patient into a provider or exempt an entire page block.
- Unknown is a valid result. Retries and resource limits must surface unresolved
  regions; absence of OCR output does not establish absence of PHI.
- Mask rendering must remain opaque and flattened. Preserve unrelated source
  pixels. When sensitive and clinical strokes overlap, report the conflict rather
  than claim both can be perfectly retained.

## Scope and data policy

- Keep local inference, the FastAPI/Flutter application, existing image formats,
  batch support, manual masks, and neutral export filenames. Introduce new APIs or
  model families only when the requested scope calls for them.
- Keep the application's current date-retaining policy as the default until the
  user changes it. The local `handwritten_phi_v1` dataset deliberately masks dates
  and times. Evaluate explicit, matching policy profiles; never silently rewrite
  labels or compare incompatible totals.
- `.runtime/`, `datasets/`, model caches, raw patient images, and real transcriptions
  remain local and ignored by Git. Commit fictional fixtures and aggregate reports
  that do not contain identifying text or paths. Do not upload documents to external
  recognition services. Model downloads do not authorize document uploads.
- The ten-page/four-patient dataset is a development seed, with no independent human
  adjudication recorded. It has mask/role annotations, not OCR transcription truth.
  Do not claim held-out handwriting accuracy or calibrate on its nominal test split
  after using those pages for development.

## Verification and completion

Use the relevant commands and diagnostic procedures in [skills.md](skills.md).
New tests should cover observable behavior: missed regions, line splits/joins,
transforms, role decisions, mask pixels, uncertainty, and bounded retries.
Do not substitute mocked reader tests for real-model evaluation.

Before declaring the beta complete, satisfy the build plan's functional gates and
paired evaluation gates. Record checkpoint revisions, policy, dataset/split,
configuration, hardware, failures, and timings. Do not claim a numerical accuracy
gain from historical reports, selected crops, or synthetic handwriting alone.
