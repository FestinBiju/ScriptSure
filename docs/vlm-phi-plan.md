# VLM-phi research and implementation plan

Created: 2026-12-07. Branch: `VLM-phi`.
Source: `FestinBiju/ScriptSure`, branch `PHI-mask`, commit
`54054576fb379f52113656f6f7c7ff59c4491041`.

Status: branch-specific planning setup. The local VLM pipeline is not implemented.
The inherited FastAPI/Flutter application still uses the original OCR pipeline.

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
    B --> C[Local VLM: PHI type, occurrence role, visual evidence]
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

The VLM interprets pixels and context. Local OCR can support localization without
being a compulsory gate for discovering handwriting. The renderer changes only mask
pixels on the original image. Audit passes are fallible evidence, not certification.

### Research modes

These names are design targets, not current environment variables or working commands.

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
checkpoint, structured VLM contracts, or VLM tests are installed by this setup.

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

Proposed ownership: `backend/app/vlm/runtime.py`, `contracts.py`, `views.py`,
`proposals.py`, `grounding.py`, `mask_plan.py`, `audit.py`, and `pipeline.py` under a
VLM package. Adapt names as responsibilities become concrete; do not create empty
scaffolds. Version prompts near the VLM implementation. Integrate through the existing
API/application shell and preserve export semantics.

## Milestones and acceptance

### V0 — Independent branch and build instructions

- [x] Create an isolated `VLM-phi` worktree directly from the verified `PHI-mask` head.
- [x] Write root AGENTS/skills instructions, this plan, and the discoverable VLM skill.
- [x] Validate documents and skill; publish this setup to GitHub and verify the remote head.

### V1 — Freeze baseline, policy, and evaluation contracts

- [ ] Run inherited checks and real-model smoke/regression; save immutable baseline
  source/config/checkpoint fingerprints and outputs under `.runtime/vlm-phi/`.
- [ ] Inventory local datasets without copying private data into tracked or synced
  paths. Preserve original annotations and record prior development exposure.
- [ ] Implement schemas for source regions, PHI/role annotations, preservation areas,
  optional line transcripts, ignore regions, and patient-disjoint split metadata.
- [ ] Implement an evaluator for leakage, strict incomplete fields, changed
  preservation ink, boundary errors, review burden, failures, latency, and memory.
- [ ] Define a versioned policy matching the inherited date-preserving behavior.
  Separate date-masking evaluation views; record excluded/overlapping annotations.

Acceptance: reproducible baseline and executable scoring contracts; unavailable
transcriptions remain unavailable. The earlier ten-page/four-patient set, if reused,
is development data and cannot support held-out claims. Validation data collection
can continue while V2–V6 engineering proceeds.

### V2 — Local runtime and failure contract

- [ ] Pin/download candidate weights and runtime; verify hashes, licence, GPU use,
  image support, JSON output behavior, memory limits, and local model identity.
- [ ] Implement loopback-only inference with bounded time/token/image limits,
  validated responses, redirect/remote-image rejection, and explicit failures.
- [ ] Disable cloud routes; verify the end-to-end path with external egress blocked
  and local loopback allowed. Include frontend assets, logs, temporary files, and
  unavailable-network/runtime tests. Avoid unrelated host-wide configuration changes.
- [ ] Add readiness reporting for actual selected mode/model; no silent fallback.

Acceptance: fictional image inference succeeds offline using the identified local
model; cloud/redirect paths cannot carry document content; malformed output, timeout,
and memory/runtime failures are visible. No claim based solely on localhost routing.

### V3 — Page interpretation and contextual proposals

- [ ] Implement page overview and overlapping high-resolution crop scheduling,
  explicit transforms, bounded work, seam reconciliation, and omitted-area reporting.
- [ ] Version prompts/schemas for PHI categories, occurrence roles, readable/unreadable
  values, evidence, and structured proposals. Handle injected instructions as data.
- [ ] Test wrapped fields, unequal baselines, small writing, patient names containing
  titles, shared patient/provider names, relatives, provider contact blocks, and
  clinical measurements/medications mistaken for identifiers or names.
- [ ] Bound schema repair/retries and preserve unknown/partial states; no hallucinated
  normalization of names, identifiers, doses, or dates.

Acceptance: candidates are linked to source views and occurrences, coverage is
accounted for, and role/interpretation errors can be measured separately from boxes.
Real handwriting evaluation supplements fictional layout tests.

### V4 — Spatial validation and mask planning

- [ ] Implement model-specific coordinate conversion, bounds/round-trip checks,
  detailed-crop validation, and duplicate/overlap reconciliation.
- [ ] Implement direct and OCR-assisted grounding as distinct experiments, including
  recovery when OCR misses a VLM-proposed field and mixed clinical/PHI lines.
- [ ] Separate proposals/decisions/committed masks, retaining rejection evidence.
  Ensure the VLM result does not inherit the old automatic-mask union.
- [ ] Implement deterministic opaque rendering; preserve manual/user-approved masks,
  unrelated pixels, source orientation, and explicit overlap/conflict review.

Acceptance: mask locations come from verified image geometry; functional tests catch
clipping, overexpansion, wrong coordinate scale, and loss of manual masks. Compare
boundary quality and actual leakage/damage rather than bounding-box IoU alone.

### V5 — Audit, retries, and review

- [ ] Add residual-PHI and overmasking audit proposals using the original and masked
  views. Treat same-model agreement as fallible, not independent verification.
- [ ] Retry only the relevant uncertain region/stage; cap attempts, crop/token/pixel
  work and elapsed time, detect no progress, and expose omitted coverage.
- [ ] Preserve committed/user masks on failures; distinguish partial output, review,
  and errors in the API. Do not emit a successful unprocessed/no-PHI page.

Acceptance: retries terminate with explicit outcomes; failures cannot reveal already
committed masks or silently approve incomplete pages; review workload is measurable.

### V6 — Application integration

- [ ] Integrate the research selector and truthful readiness/status into FastAPI.
  Reserve local API port 8001; keep earlier worktrees and servers independent.
- [ ] Add review highlights, decision/boundary reasons, and manual corrections to
  Flutter without exposing raw model internals in the user flow.
- [ ] Verify single/batch uploads, partial failures, limits, manual edits, flattened
  PNG/ZIP export, neutral filenames, metadata stripping, and offline static assets.
- [ ] Document actual installation, model provisioning, startup, mode selection,
  shutdown, and rollback commands after implementation.

Acceptance: the selected VLM mode is verifiable end to end; UI/API/export checks pass
and private document handling stays local during the complete workflow.

### V7 — Paired research results and completion

- [ ] Run legacy/direct/grounded comparisons under identical policy/corpus/hardware.
  Pin every model/prompt/runtime change; ablate crop strategy and geometry support.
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

**Next action:** begin V1 by running the inherited baseline in this worktree's own
environment and establishing the local
evaluation contracts. Proceed to V2 local model provisioning and offline inference
while independent annotations are collected.
