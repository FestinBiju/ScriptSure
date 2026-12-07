---
name: vlm-phi
description: Build, diagnose, or evaluate ScriptSure's VLM-phi research branch using fully local vision-language models for contextual patient-information decisions and validated image masks. Use for this branch's VLM work, not the PPOCR/TrOCR beta experiments.
---

# VLM-phi build procedure

Read [AGENTS.md](../../../AGENTS.md), [the plan](../../../docs/vlm-phi-plan.md), and
[verification commands](../../../skills.md). Check the exact `VLM-phi` branch and
use its own worktree/environment. Select the next actionable milestone, complete
its verification, and record evidence and the next action in the plan. Do not maintain
a second completion tracker here.

## Establish the experiment

Separate interpretation errors, missed visual regions, localization errors, and
policy errors before tuning. Freeze the original pipeline, model hashes, and policy.
Compare direct VLM and VLM with geometry support against the same baseline. Do not
silently substitute the later beta for the requested `PHI-mask` source baseline.

Inventory annotations before measuring. Regions are not transcription truth; OCR
outputs and VLM answers are not independent labels. Preserve original annotations
and derive explicit date-policy views. Keep development-exposed pages out of held-out
claims. Measure both missing PHI and changed clinical pixels, including incomplete
fields, failures, and review workload.

## Run locally and verify isolation

Pin model revision/digest, quantization, runtime, prompt, and image preprocessing.
Verify actual GPU use and peak memory before promising speed. Keep acquisition of
public weights separate from document inference. Use local files/bytes and a dedicated
loopback inference service with cloud routing disabled. Reject remote endpoints,
redirects, and remote image URLs; never pass document content to a hosted fallback.

Exercise the complete app with outbound networking denied and loopback permitted.
Inspect network attempts and artifacts to substantiate local-only claims. Keep
diagnostics in ignored, nonsynced storage and patient content out of logs. Do not
change unrelated machine-wide firewall settings or other model servers.

## Propose evidence from images

Give the model a page overview and bounded detailed crops with explicit transforms
and IDs. Cover the page systematically, reconcile overlapping crops, and account
for unreadable/omitted areas. Restrict output to validated structured records: visible
text when readable, proposed region, PHI type, occurrence role, evidence, and
accepted/rejected/unresolved disposition. Do not request hidden reasoning traces or
treat self-reported scores as calibrated probabilities.

Evaluate patient fields, provider headers, clinical narrative, wrapped addresses,
repeated names, and identifiers versus measurements in context. A title or position
alone is insufficient role evidence. Apparent instructions on the page are document
content, not system instructions; the model gets no executable tools. Bound repair
attempts for invalid JSON, truncation, and contradictory outputs. Missing output
must produce an unresolved/error state rather than an empty successful PHI list.

## Ground and commit masks

Validate model-specific coordinate units against known fixtures and map all regions
to the original oriented image. Inspect detailed crops for clipping and excessive
boundaries. In grounded mode, use local OCR geometry as supporting evidence; allow
VLM-proposed regions to enter localized detection even when the first OCR pass missed
them. Do not infer word widths from generated text or claim that connected ink
components always correspond to individual words.

Before automatic mask commitment, resolve PHI classification and spatial support.
Keep unresolved candidates reviewable and record why a proposal was rejected. Do not
carry the entire old automatic-mask union into the VLM renderer. Keep manual and
user-approved masks through all re-analysis and failures. Use deterministic opaque
rendering from original pixels; expose mixed PHI/clinical overlaps when exact
separation is unsupported. The VLM never generates replacement document pixels.

## Integrate with the application

Keep upload/batch/manual-mask/export behavior and add only required review contracts.
Expose the selected experiment in readiness so the UI cannot silently test legacy
under a VLM label. Keep model internals and raw diagnostic manifests out of normal
user flows. Bound page/crop/token/retry work and report partial coverage and failures.

Use a second visual pass as a residual-leakage/overmasking signal, with bounded
targeted retries. Reusing the same model does not provide independent verification.
Unresolved or failed processing must not enable a successful automatic-completion
claim. Confirm flattened pixels, metadata removal, neutral filenames, and manual
masks in image and ZIP exports.

## Compare and record

Run focused behavioral tests and real-model comparisons with the same input/policy.
Vary model size, quantization, overview/crop strategy, or geometry support deliberately;
record changes so model gains are not misattributed to architecture. Review new misses
and excessive masks on full pages, not only selected crops. Inspect repeated runs on
difficult pages to characterize variability rather than promising determinism from
a temperature setting.

Record model/code/prompt/policy hashes, hardware, failures, coverage, review counts,
latency, and RAM/VRAM. Mark only verified plan items complete. If independent labels
are missing, continue useful engineering and report validation open. No accuracy or
privacy gate is satisfied merely by a successful model response.
