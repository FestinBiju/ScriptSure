# VLM-phi research and implementation plan

Created: 2026-12-07. Branch: `VLM-phi`.
Source: `FestinBiju/ScriptSure`, branch `PHI-mask`, commit
`54054576fb379f52113656f6f7c7ff59c4491041`.

Status: VLM implementation and review UI built; pinned local model running; paired
development comparison completed and **accuracy improvement gate failed**. Both VLM
modes left 29/30 fields incomplete versus 28/30 for the original baseline, with
substantially more exposed sensitive ink. Independent accuracy and OS-egress gates
remain open. See [measured results](vlm-validation-2026-12-07.md). Original launchers
and default mode retain the inherited OCR comparator.

## Objective and experimental boundary

Use a fully local vision-language model to distinguish patient information from
clinical/provider information in document images, then validate precise locations
before masking. Improve both exposed PHI and unnecessary masking on full pages,
including uneven multiline handwriting. All inference stays on the user's machine.

This is a distinct research branch, not a continuation of the PPOCR/TrOCR beta.
Retain the inherited application shell and original source baseline for comparison.
Do not merge the beta branch or inherit its masks, test counts, or validation claims.
Generic geometry/evaluation utilities may be selectively reused after review with
their source and adaptation recorded. Keep this worktree's environment, outputs,
model configuration, prompts, and run manifests separate.

Scope includes local inference, structured PHI decisions, spatial validation, review
UI integration, image/batch/manual masking, flattened exports, and reproducible
evaluation. Keep English PNG/JPEG/still-WebP support and the current upload limits.
Cloud inference, deployment, PDFs, new languages, and fine-tuning are not initial
milestones. Fine-tuning is a later experiment requiring appropriate labeled data.

## Proposed architecture

```mermaid
flowchart TD
    A[Original oriented image] --> B[Page overview and detailed crops]
    B --> R[Local VLM page reading for fallible context]
    R --> C[Local VLM: PHI type, occurrence role, visual evidence]
    B --> C
    C --> D[Validated candidate records]
    D --> E[Coordinate and boundary verification]
    O[Optional local OCR geometry] --> E
    E --> F[Accepted automatic mask plan]
    E --> G[Unresolved regions for review]
    M[Manual and user-approved masks] --> H[Deterministic opaque renderer]
    F --> H
    A --> H
    H --> I[Residual PHI and clinical preservation audit]
    I --> G
    I --> J[Bounded targeted retry]
    J --> B
```

The VLM interprets pixels and a bounded, fallible local page reading. Each localization
request contains one image coordinate frame, preventing overview/crop scale confusion.
Local OCR can support localization without
being a compulsory gate for discovering handwriting. The renderer changes only mask
pixels on the original image. Audit passes are fallible evidence, not certification.

### Research modes

Select these implemented modes with `PHI_PIPELINE`; the dedicated launcher supports
the two VLM modes on port 8001. See [local setup](vlm-local-setup.md).

| Mode | PHI decisions | Localization and use |
| --- | --- | --- |
| `legacy` | Frozen inherited OCR/context pipeline | Original masks; source control experiment |
| `vlm-direct` | Local VLM from overview and crops | VLM proposals with coordinate/crop/boundary validation; no OCR dependency |
| `vlm-grounded` | Same local VLM and policy | Optional local OCR geometry plus local verification; test whether boundaries improve |

The later `codex/phi-beta-2` build can be an additional explicitly named comparator
if available locally, pinned independently. It is not the source branch or a required
runtime dependency. Initial selection between direct and grounded modes is an
experimental result, not an assumption.

### Mask commitment and uncertainty

Automatic candidates remain proposals until both contextual PHI evidence and location
are assessed. The VLM path must not automatically union legacy masks: inherited false
positives would otherwise survive every improvement. Record rejected candidates and
their evidence so reduced masking cannot hide new PHI misses. Preserve manual and
user-approved masks unconditionally. Once masks are committed for a run, retries or
model failures cannot silently remove them; revisions require a new validated plan.

An unreadable patient field may have supported geometry without a readable value.
An unknown role or ambiguous boundary remains reviewable. Avoid automatic whole-line
or whole-page expansion merely to suppress uncertainty. Inseparable clinical/PHI
strokes must be reported as a conflict. Failed processing must not be labeled a
successful no-PHI document or silently replaced by the legacy pipeline.

## Starting point and model experiment

At the source commit, `backend/app/pipeline.py` loads `LocalOCR`, `PhiDetector`, and
the ensemble `HandwritingRefiner` in `refinement.py`. It does not contain the later
split TrOCR adapter, beta selector, or beta evaluation modules. No VLM runtime,
checkpoint, structured VLM contracts, or VLM tests were present in the original setup.
The new implementation is isolated under `backend/app/vlm/`.

Initial candidates: pinned quantized Qwen3-VL-8B-Instruct and a 4B comparison. Use
native Windows Ollama as the first runtime to assess; change it only with a recorded
compatibility/performance reason. These are candidates, not measured winners.
The model's document/OCR and grounding features do not establish PHI accuracy.
Model acquisition and inference must be separate operations.

Hardware observed during ideation: RTX 5070 Ti Laptop GPU, about 12 GB VRAM, and
32 GB system RAM. Re-inventory before execution, measure actual accelerator use,
and budget vision tokens, context/KV cache, crop count, concurrency, and peak memory.
Quantized weight size is not total runtime memory. Start with concurrency one.

Official references consulted for candidate selection:

- [Qwen3-VL-8B-Instruct](https://huggingface.co/Qwen/Qwen3-VL-8B-Instruct)
- [Qwen3-VL-4B-Instruct](https://huggingface.co/Qwen/Qwen3-VL-4B-Instruct)
- [Ollama Qwen3-VL models](https://ollama.com/library/qwen3-vl)
- [Ollama local configuration](https://docs.ollama.com/faq)
- [Ollama cloud routing distinction](https://docs.ollama.com/cloud/faq)

Recheck runtime support and exact local model tags/revisions before installation.
Do not call hosted inference examples from model cards with private documents.

## Contracts and ownership

Prefer focused typed records and validated JSON schemas over a generic agent framework.
The VLM has no executable tools. Prompts request compact observable evidence, not
hidden reasoning or a self-declared safety score.

| Record | Required fields |
| --- | --- |
| Page/view | Source dimensions and orientation; view/crop ID; invertible transform; coverage status |
| VLM run | Pinned runtime/model/quantization/prompt hashes; decoding and image settings; termination/failure reason |
| Candidate | Stable occurrence ID; visible text or unreadable state; proposed polygon; type; patient/relative/provider/clinical/unknown role; supporting/conflicting evidence |
| Decision | Candidate and policy IDs; accepted/rejected/unresolved state; evidence references; localization status |
| Mask plan | Source polygons; committed/proposed state; automatic/manual origin; linked decision; boundary/overlap conflicts |
| Review item | Source region; concrete unresolved reason; original/candidate link; user disposition |
| Evaluation run | Source/model/prompt/policy/input hashes; dataset splits; per-page outputs/failures; timings/RAM/VRAM; mode and ablations |

Implemented ownership: `backend/app/vlm/runtime.py`, `contracts.py`, `views.py`,
`proposals.py`, `grounding.py`, `mask_plan.py`, and `pipeline.py`. Audit orchestration
lives in the pipeline, with versioned instructions in `prompts.py`. FastAPI/Flutter
provide the existing application shell plus VLM readiness and review contracts.

## Milestones and acceptance

### V0 — Independent branch and build instructions

- [x] Create an isolated `VLM-phi` worktree directly from the verified `PHI-mask` head.
- [x] Write root AGENTS/skills instructions, this plan, and the discoverable VLM skill.
- [x] Validate documents and skill; publish this setup to GitHub and verify the remote head.

### V1 — Freeze baseline, policy, and evaluation contracts

- [x] Run inherited checks and real-model smoke/regression; save immutable baseline
  source/config/checkpoint fingerprints and outputs under `.runtime/vlm-phi/`.
- [x] Inventory local datasets without copying private data into tracked or synced
  paths. Preserve original annotations and record prior development exposure.
- [x] Implement schemas for source regions, PHI/role annotations, preservation areas,
  optional line transcripts, ignore regions, and patient-disjoint split metadata.
- [x] Implement an evaluator for leakage, strict incomplete fields, changed
  preservation ink, boundary errors, review burden, failures, latency, and memory.
- [x] Define a versioned policy matching the inherited date-preserving behavior.
  Separate date-masking evaluation views; record excluded/overlapping annotations.

Acceptance: reproducible baseline and executable scoring contracts; unavailable
transcriptions remain unavailable. The earlier ten-page/four-patient set, if reused,
is development data and cannot support held-out claims. Validation data collection
can continue while V2–V6 engineering proceeds.

### V2 — Local runtime and failure contract

- [x] Pin/download candidate weights and runtime; verify hashes, licence, GPU use,
  image support, JSON output behavior, memory limits, and local model identity.
- [x] Implement loopback-only inference with bounded time/token/image limits,
  validated responses, redirect/remote-image rejection, and explicit failures.
- [ ] Disable cloud routes; verify the end-to-end path with external egress blocked
  and local loopback allowed. Include frontend assets, logs, temporary files, and
  unavailable-network/runtime tests. Avoid unrelated host-wide configuration changes.
- [x] Add readiness reporting for actual selected mode/model; no silent fallback.

Acceptance: fictional image inference succeeds offline using the identified local
model; cloud/redirect paths cannot carry document content; malformed output, timeout,
and memory/runtime failures are visible. No claim based solely on localhost routing.

### V3 — Page interpretation and contextual proposals

- [x] Implement page overview and overlapping high-resolution crop scheduling,
  explicit transforms, bounded work, seam reconciliation, and omitted-area reporting.
- [x] Version prompts/schemas for PHI categories, occurrence roles, readable/unreadable
  values, evidence, and structured proposals. Handle injected instructions as data.
- [ ] Test wrapped fields, unequal baselines, small writing, patient names containing
  titles, shared patient/provider names, relatives, provider contact blocks, and
  clinical measurements/medications mistaken for identifiers or names.
- [x] Bound schema repair/retries and preserve unknown/partial states; no hallucinated
  normalization of names, identifiers, doses, or dates.

Acceptance: candidates are linked to source views and occurrences, coverage is
accounted for, and role/interpretation errors can be measured separately from boxes.
Real handwriting evaluation supplements fictional layout tests.

### V4 — Spatial validation and mask planning

- [x] Implement model-specific coordinate conversion, bounds/round-trip checks,
  detailed-crop validation, and duplicate/overlap reconciliation.
- [x] Implement direct and OCR-assisted grounding as distinct experiments, including
  recovery when OCR misses a VLM-proposed field and mixed clinical/PHI lines.
- [x] Separate proposals/decisions/committed masks, retaining rejection evidence.
  Ensure the VLM result does not inherit the old automatic-mask union.
- [x] Implement deterministic opaque rendering; preserve manual/user-approved masks,
  unrelated pixels, source orientation, and explicit overlap/conflict review.

Acceptance: mask locations come from verified image geometry; functional tests catch
clipping, overexpansion, wrong coordinate scale, and loss of manual masks. Compare
boundary quality and actual leakage/damage rather than bounding-box IoU alone.

### V5 — Audit, retries, and review

- [x] Add residual-PHI and overmasking audit proposals using the original and masked
  views. Treat same-model agreement as fallible, not independent verification.
- [x] Retry only the relevant uncertain region/stage; cap attempts, crop/token/pixel
  work and elapsed time, detect no progress, and expose omitted coverage.
- [x] Preserve committed/user masks on failures; distinguish partial output, review,
  and errors in the API. Do not emit a successful unprocessed/no-PHI page.

Acceptance: retries terminate with explicit outcomes; failures cannot reveal already
committed masks or silently approve incomplete pages; review workload is measurable.

### V6 — Application integration

- [x] Integrate the research selector and truthful readiness/status into FastAPI.
  Reserve local API port 8001; keep earlier worktrees and servers independent.
- [x] Add review highlights, decision/boundary reasons, and manual corrections to
  Flutter without exposing raw model internals in the user flow.
- [x] Verify single/batch uploads, partial failures, limits, manual edits, flattened
  PNG/ZIP export, neutral filenames, metadata stripping, and bundled static assets.
  OS-level outbound-denied workflow remains open under V2.
- [x] Document actual installation, model provisioning, startup, mode selection,
  shutdown, and rollback commands after implementation.

Acceptance: the selected VLM mode is verifiable end to end; UI/API/export checks pass
and private document handling stays local during the complete workflow.

### V7 — Paired research results and completion

- [x] Run legacy/direct/grounded comparisons under identical policy/corpus/hardware.
  Pin model/prompt/runtime changes; record failed accuracy gates as failed.
- [ ] Complete crop/context/audit ablations and the separately pinned 4B comparison.
- [ ] Review full-page outputs and every new miss/overmask; record results by field
  type, role, handwriting/layout quality, and unresolved cases.
- [ ] Measure cold/warm latency, p50/p95, peak RAM/VRAM, coverage/limit hits, failures,
  review burden, and repeated-run variability on difficult documents.
- [ ] Evaluate on a fresh independently reviewed patient-disjoint partition; keep
  writer/template/institution separation where metadata permits. Never tune on it.
- [ ] Meet the gates below, document remaining limits, and mark implementation and
  validation status separately. Preserve comparison modes and research branch history.

## Completion gates

Both user objectives matter. On the declared paired target corpus require fewer
missed/partially masked sensitive fields and less changed preservation ink when
baseline errors exist. A zero-error metric must not regress. Report exposed sensitive
ink too, so small remaining leaks are not hidden by average box coverage. Do not trade
away patient fields or clinical content silently to improve an aggregate score.

Strict field completion requires all evaluable sensitive ink covered. Declare the
ink threshold, mask-opacity criterion, annotation denominator, ignored areas, and
conflict stratum before comparison. Include every input in failure/coverage accounting.
Do not present abstention as accuracy or a rendered artifact as de-identification.

Functional completion also requires verified local-only operation, reliable error
states, bounded work, preserved manual masks, and correct opaque exports. Establish
a practical latency/memory budget from the measured baseline before promotion; no
speed or accuracy percentage is promised in advance. Quantify consistency with
independent data and repeated runs, not a temperature-zero claim.

If engineering is complete but independent data is unavailable, report
"implementation complete; validation open" and keep the mode experimental. If either
error objective regresses, report the tradeoff and continue research. A successful
demo does not close V7.

## Evidence ledger and next action

| Date | Stage | Evidence | Status |
| --- | --- | --- | --- |
| 2026-12-07 | V0 | Verified source `5405457`; isolated worktree; skill validator and all five documents' links/fences/whitespace pass; setup commit `2893360` pushed and GitHub head verified; earlier beta checkout remains clean at `db69359` | Planning setup complete; no VLM implementation or accuracy measurements |

Future entries include code/model/prompt/policy hashes, command, corpus/split, actual
result, hardware, private local evidence path, and unresolved gate. Do not copy patient
content into this ledger. Historical beta measurements are not VLM results.

**Next action:** keep the working app available for local research; adjudicate full-page
misses locally to separate discovery, role and boundary failures before another model
or prompt experiment. Obtain fresh patient-disjoint annotations and perform a scoped
outbound-denied runtime test. Neither a successful demo nor abstention closes these gates.


### Implementation evidence (2026-12-07)

- Frozen source archive, ONNX hashes and original checks are under
  `.runtime/vlm-phi/baseline/`: 109 inherited tests, Ruff, two real OCR smoke passes
  (1666/1080 ms), and 12 readable regression cases passing; unreadable case remains review.
- New focused tests cover runtime identity/cloud/redirect/proxy rejection, failure
  states, transforms, occurrence conflicts, commitment, audits, exact mask pixels,
  manual masks and original-black-ink scoring. Flutter tests exercise upload flow,
  review navigation and explicit restoration retaining manual masks.
- Baseline paired development run: 10 inputs, zero failures, 30 evaluated sensitive
  fields, 28 strictly incomplete; 37,027 / 82,007 sensitive ink pixels exposed;
  46,470 / 616,485 preservation ink pixels changed. Threshold 170; opacity requires
  exact black pixels inside the actual committed mask bitmap. Pixel counts depend on
  annotations; these data have prior development exposure and no independent text truth.
- Generic utilities selectively reviewed from `db69359`: geometry/evaluation schemas,
  corpus conversion, and frontend review highlights. Adaptations remove beta pipeline
  dependencies, prohibit exposed validation/test relabeling, add mask-bitmap scoring,
  and provide VLM-specific fields and manual restoration. No beta PHI decisions or
  automatic mask unions were imported. The legacy renderer only gained an optional
  evaluation mask trace; its output logic remains unchanged.
- Local RTX 5070 Ti Laptop GPU (12,227 MiB VRAM), 32 GB RAM; portable Ollama 0.40.21
  archive pinned and hash-verified, dedicated port/cache and cloud disablement verified.
  Local GPU inference was subsequently verified below; OS-level egress-denied operation
  remains unverified.
- Implementation limits: 240-second cooperative inference budget plus OCR/rendering
  overhead. Same-model audit is fallible. Both VLM modes always return review status.
  Optional cached PPOCR supplies literal-span geometry only; direct mode uses no OCR.

### Runtime and interface verification

- Local Qwen3-VL 8.2B Instruct, Q4_K_M, full digest
  `70e58e37beb15464e19aa903dedb2cba828b89c0fb186f75ff2738c7347b96eb`;
  Ollama 0.40.21, model Apache licence captured locally. The runtime reports the same
  6,639,017,000 bytes of loaded model and VRAM placement; measured GPU utilization
  reached 96%. Device-wide peak during fictional evaluation was 8,395 MiB, including
  other applications. The first cold request included about 31 seconds of model loading.
- Backend checks: 148 tests and Ruff pass. Flutter: 12 tests, analyzer and release web
  build pass. The browser exposed an unbundled-font dependency; Roboto plus the needed
  fallback fonts are now bundled with licences and fallback URLs point locally.
  The real browser renders the Local VLM interface with the same-origin policy enabled.
- Local diagnostic iterations found label/value conflation, coordinate confusion with
  differently scaled image pairs, clipped strokes and insufficient narrative context.
  Current schema separates contextual decisions from a single-crop geometric check;
  selected policy is deterministic over model-proposed kind/role/evidence. Bounded
  connected-stroke completion can extend a verified value by at most six pixels;
  continuation beyond that margin or unrelated ink causes review. It is not a word
  detector and cannot establish an unreadable field's transcription.
- Initial whole-page reading is local VLM inference, not a PPOCR transcript. It remains
  fallible/untrusted context and is saved only in explicitly requested private traces.
  `--no-context` records an ablation. Detailed scans use one image and that context.
- Two development-tuned fictional controls: direct VLM covered 8/8 annotated sensitive
  fields with zero exposed or changed preservation ink; grounded VLM exposed 136 ink
  pixels across three incomplete fields while preserving annotated clinical/provider ink.
  These are script-font controls, not a handwriting accuracy claim.
- Interrupted development prototypes are marked as such in local artifacts and excluded
  from the final paired result. Real-page outputs are not uploaded for agent inspection.
  Full-page patient-content review must stay local.

### Paired outcome and limits

- All three modes processed the same ten development pages with no runtime failures.
  Direct mode: 29/30 incomplete fields, 81,770/82,007 sensitive ink pixels exposed,
  zero changed preservation ink, warm p50/p95 63.75/92.00 seconds, 62 review regions.
  Grounded mode: 29/30 incomplete fields, 78,176 sensitive ink pixels exposed, zero
  changed preservation ink, warm p50/p95 67.06/93.98 seconds, 76 review regions.
- Both VLM modes fail the joint improvement gate against baseline 28 incomplete fields,
  37,027 exposed sensitive pixels and 46,470 changed preservation pixels. The zero
  preservation damage is predominantly abstention and must not be presented as an
  overall accuracy improvement. All VLM outputs remain review-required.
- Final direct/grounded source hashes and corpus hashes match. Full manifests and
  private outputs remain under `.runtime/vlm-phi/evaluation/`; only aggregate results
  are committed in [the validation report](vlm-validation-2026-12-07.md).
- Browser verified fictional example, batch, review highlights, manual mask/restore,
  explicit invalid-image failure, PNG and ZIP exports. Exported pixels are opaque,
  neutral filenames carry no source identity, manual masks survive restoration, and
  ZIP/PNG edited bytes match. No patient metadata remains; PNG color metadata is allowed.
  No browser warnings/errors were observed. This does not substitute for V2's OS test.
- Implementation is available for research. Independent accuracy, full-page error
  adjudication, repeated-run variability, model/strategy ablations and OS-level egress
  denial remain open; the version is not validated complete under the gates above.
