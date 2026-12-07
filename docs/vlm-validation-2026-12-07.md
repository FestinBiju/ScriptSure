# VLM research validation — 2026-12-07

The local VLM implementation is built, but it has **not demonstrated the requested
accuracy improvement**. Direct VLM leaves substantially more annotated patient ink
visible than the original OCR baseline. Reduced preservation damage does not offset
that failure. Keep this branch experimental and review complete documents manually.

## Paired development comparison

All modes use the same ten pages from four patients and the explicit
`patient-fields-preserve-dates-v1` application policy. These pages were previously
used for development, lack independent role/transcription adjudication, and are not
an exhaustive or held-out benchmark. There are 30 evaluable sensitive fields,
82,007 sensitive ink pixels and 616,485 preservation ink pixels; scored overlap is
zero. Dates are excluded by the declared application policy, not silently relabeled.

Ink threshold is 170. Coverage requires RGB exactly black **inside the actual
committed mask bitmap**; original black writing does not count as a mask. A field is
incomplete if any evaluable sensitive ink remains. Failed pages count as exposed;
preservation on failed pages is not reported as zero damage. Every input is counted.

| Mode | Incomplete fields / 30 | Exposed sensitive ink / 82,007 | Changed preservation ink / 616,485 | Warm p50 / p95 | Review areas |
| --- | ---: | ---: | ---: | ---: | ---: |
| Original OCR | 28 | 37,027 | 46,470 | 1.84s / 2.23s | 0 |
| VLM direct | 29 | 81,770 | 0 | 63.75s / 92.00s | 62 |
| VLM + OCR geometry | 29 | 78,176 | 0 | 67.06s / 93.98s | 76 |

All three runs processed all ten inputs with zero runtime failures. Direct VLM left
99.71% of annotated sensitive ink exposed; geometry support left 95.33%, versus
45.15% for the original baseline. Both VLM modes fail the joint improvement gate.
Backend peak RSS was 618,672,128 bytes for legacy, 134,402,048 for direct, and
444,776,448 for grounded; these figures exclude the separate model runtime.

Both VLM runs processed 46/46 planned views; one page in each reached a processing
limit. Direct mode made 104 calls, proposed 254 candidates and accepted two masks;
grounded made 93 calls, proposed 262 candidates and accepted five. Each preserved
197 candidate occurrences. All ten same-model audits reported complete in each run,
despite the measured leakage. Audit completion is not evidence that a page is clean.
The final paired VLM source hashes and corpus hashes match.

No runtime exception is necessary for an accuracy failure: a page can return a
valid review result while leaving most identifiers visible. Review counts are
proposed review areas, not the number of all missed fields. The baseline's zero
review-region count reflects its older response contract, not zero review burden.

## Functional evidence

- Backend: 148 tests and Ruff pass. Tests cover model/cloud identity, loopback and
  redirect/proxy restrictions, malformed outputs, timeout/budget behavior, transforms,
  occurrence conflicts, mixed boundaries, manual masks, deterministic opaque pixels,
  metadata removal, partial batch failures, limits and evaluation denominators.
- Flutter: 12 tests, analyzer and release web build pass. Review highlights do not
  enter exports; explicit restoration retains manual masks. Roboto and required
  fallback fonts are bundled after browser verification exposed a remote dependency.
- Both VLM modes always return `needs_review`. Field readings are labeled as selected
  fields rather than full transcriptions. Empty confirmed masks explicitly prompt
  manual inspection. No automatic legacy-mask union or hosted fallback is used.

- Actual browser: fictional example processed in 61.0 seconds with explicit review
  status; highlights and manual masking worked. Restoring address/phone pixels
  retained a manually added relative-name mask. PNG and three-image ZIP downloads
  used neutral filenames, fully opaque pixels and no patient metadata (one PNG kept
  only an sRGB color-profile marker). The ZIP's edited image exactly matched the PNG;
  sampled manual-mask pixels stayed black after restoration/export. Invalid input
  displayed a failure and retry control while the three completed images remained
  exportable. Browser console had no warnings/errors during this check.
- Private fictional browser artifacts and pixel checks are in
  `.runtime/vlm-phi/browser-validation/`. No real document was displayed to cloud
  inspection tools. The API reports the locked local model and actual mode; the
  earlier server on port 8000 remained responsive and its checkout unchanged.

Two fictional script-font pages used during development contained eight annotated
sensitive fields. Direct mode left zero fields incomplete, zero sensitive ink
exposed and zero preservation ink changed; grounded mode left three incomplete
fields with 136 exposed ink pixels and zero preservation damage. Warm p50 times
were 15.44 and 9.77 seconds respectively. These controls exercise layouts, shared
patient/provider names, relatives, wrapped addresses, clinical measurements and
instruction-like page text. They are not real handwriting or independent accuracy
evidence. They used the current page-reading design before the final detail-scan
single-image change; their small dimensions never invoked that changed detail path.

## Reproducibility and resources

- Original comparator: `PHI-mask` commit
  `54054576fb379f52113656f6f7c7ff59c4491041`, with an optional evaluation mask trace
  added without changing its mask logic. Baseline archive and ONNX hashes are saved
  privately under `.runtime/vlm-phi/baseline/`.
- Model: `qwen3-vl:8b-instruct-q4_K_M`, 8.2B parameters, Q4_K_M, digest
  `70e58e37beb15464e19aa903dedb2cba828b89c0fb186f75ff2738c7347b96eb`.
  Ollama 0.40.21; Apache model licence captured locally.
- Hardware: NVIDIA RTX 5070 Ti Laptop GPU, 12,227 MiB VRAM, 32 GB RAM. Runtime
  reported 6,639,017,000 bytes loaded on GPU; observed utilization reached 96%.
  Device-wide sampled peak was 8,395 MiB, including other applications.
- The first cold fictional inference included approximately 31 seconds of model
  loading and CUDA warmup; its page took 93.8 seconds. Table times are warm-model
  runs and should not be presented as cold-start performance.
- An observed inference-process working set was 9,646,616,576 bytes, with a lifetime
  peak of 10,208,329,728 bytes. Ollama's server working set was 88,096,768 bytes and
  lifetime peak 97,886,208 bytes. These observations are not isolated per-page peaks.
- Prompt SHA256:
  `1a13dce2740b60bd984212229ad1a03abc5972261e44dbee558e2b650a8db9e4`.
  Policy/schema source SHA256:
  `2f5ffe8a9152f4066e09f288792d3e25a4d5155cb7b8ba06289c351da9af0b5c`.
  Manifests record every Python source hash, settings, input hashes, model lock and
  explicit subset. They were captured before the implementation commit, so the
  recorded Git HEAD alone is not a complete source identity; per-file hashes are.
- Actual paired artifacts: `.runtime/vlm-phi/evaluation/legacy-development/`,
  `release-direct-development/`, and `release-grounded-development/`. Private
  traces, mask bitmaps and flattened outputs stay ignored in this nonsynced worktree.
  Interrupted prototypes are marked and excluded from these comparisons.

Run the commands in [skills.md](../skills.md) against a new output directory to
reproduce a comparison. `--no-context`, `--max-views 1` and `--no-audit` record explicit
ablations; a separate 4B model lock is supported by provisioning/evaluation. A full
ablation grid and 4B comparison were not executed in this build.

## Local processing and open gates

The pinned runtime performs local GPU inference with cloud features disabled. The
client verifies cloud status and exact model/runtime identity before image requests,
accepts numeric loopback only, bypasses environment proxies, rejects redirects, and
embeds image bytes. It provides no executable model tools. The API binds to loopback,
sanitizes failures and disables response caching; the frontend uses same-origin
resources. Model acquisition is separate from document processing.

**OS-level outbound-denied validation is still open.** The Windows session was not
elevated; no unrelated firewall configuration was changed. Readiness deliberately
reports `external_egress_verified: false`. Localhost routing and cloud disablement
are useful controls, but they do not establish OS network isolation.

Independent patient-disjoint labels, local full-page adjudication of all new errors,
repeated difficult-page variability, and a practical deployment latency budget also
remain open. Temperature zero does not establish consistency. The same-model audit
is fallible and is not ground truth. This selected-category, date-preserving research
profile is not a certified de-identification system.

Next research should separate omitted identifiers, incorrect occurrence roles and
boundary abstentions using locally adjudicated full pages before changing the model
or tuning more prompts. Preserve these failed results so later approaches can be
compared honestly against both objectives.
