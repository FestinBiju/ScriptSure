---
name: phi-beta-2
description: Implement, diagnose, or validate the PHI mask beta 2 pipeline in this repository using PPOCR and TrOCR, including full-page handwriting segmentation, patient/provider context, and precise masking. Use for this project's beta work, not unrelated OCR projects.
---

# PHI beta 2 build workflow

Read the repository [AGENTS.md](../../../AGENTS.md) and
[build plan](../../../docs/phi-beta-2-plan.md). Select the next actionable milestone
and the workflow below. Verification commands are in [skills.md](../../../skills.md).
Keep completion evidence in the plan; do not duplicate a second milestone tracker.

## Diagnose before tuning

Separate four causes: missing detection, incorrect line segmentation, incorrect
reading, and incorrect PHI/role or mask localization. Inspect source geometry and
the intermediate crop before changing recognition thresholds.

Use three controlled substitutions where annotations exist:

1. Supply independently annotated line crops to the same readers.
2. Supply reference text and its spatial links to the PHI layer.
3. Supply reference PHI spans/regions to mask rendering.

Record improvements and remaining errors separately. Reference-input results are
diagnostics, not end-to-end model accuracy. Existing polygon masks are not line
transcriptions. Do not turn model-generated labels into independent ground truth.

## Detection and line reconstruction

Begin with a whole-page pass and explicit source-coordinate transforms. Add
overlapping tiles to recover writing lost through downscaling. Reconcile duplicates
by geometry and provenance; do not merge neighboring lines solely because their
rectangles overlap. Preserve cropped fragments near tile edges for reconciliation.

Group local writing before finding baselines. Use detector geometry plus local ink
evidence to join fragments and split multiline crops. Local slope can differ from
global page rotation. Test uneven spacing, curved/slanted lines, ascenders,
descenders, touching strokes, form rules, stamps, columns, and tile seams.

Keep alternative segmentations when uncertain; bound their count. Residual ink
coverage can suggest a retry but cannot establish that an area is text or PHI.
Synthetic fonts test geometry only; use real handwriting for accuracy evaluation.

## Recognition and document context

Keep readings attached to stable region and segmentation IDs. Preserve each
reader's raw score and provenance. Compare whole supported candidates; do not
splice a fluent name or clinical phrase from inconsistent outputs.

Route on crop quality, likely handwriting, field sensitivity, segmentation
uncertainty, and disagreement. A high PPOCR score alone must not exclude a risky
field from checking. Use bounded variants only when needed. Preserve digits,
units, identifiers, and names as written; format checks reject candidates rather
than invent replacements. Calibrated probabilities require a separate labeled
validation partition; otherwise expose evidence categories, not fake probabilities.

Build block-local reading order and label/value/continuation relationships before
PHI classification. Apply the existing NER and deterministic patterns with role
evidence. Bound propagation at columns and field/clinical boundaries; retain
occurrence-specific roles for repeated names. An explicit patient field takes
precedence over a doctor title within its value. Unknown roles remain reviewable.

## Masking, integration, and review

Use source-coordinate geometry, not generated word lengths. Validate any reused
PPOCR alignment against the selected reading. Try localized re-detection for mixed
PHI/clinical lines. If no reliable boundary exists, retain a conservative mask and
explain the conflict; do not claim exact localization or erase a committed mask.

Track proposed and committed masks separately. Integrate the new path behind a
reversible pipeline selection with the legacy path available for paired evaluation.
Keep current response fields stable and add region-linked review reasons. Do not
expose debug manifests, model internals, or identifying logs in the product flow.

Retries must target the failed stage, have explicit budgets, deduplicate repeated
work, and terminate on success, no useful change, or budget exhaustion. Report
unprocessed regions when a limit is hit. Model failures must preserve already
established masks and cannot turn the document into a successful automatic result.

## Measure and close a milestone

Run focused behavioral tests, then the applicable integration and real-model gates.
Measure missing PHI and unwanted clinical masking independently; improved character
error rate does not prove improved redaction. Compare the same documents, policy,
checkpoints, and hardware. Include error cases and resource-limit failures.

Review the produced masks on representative full pages, not just isolated crops.
Update the plan with commands/results, configuration, evidence paths, limitations,
and the next action. Mark only verified checklist items complete. If additional
data is required, finish independent implementation work and identify precisely
which validation gate remains open.
