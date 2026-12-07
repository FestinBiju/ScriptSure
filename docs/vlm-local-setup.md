# Local VLM setup and operation

This branch uses local Qwen3-VL instruct weights through a dedicated Ollama process.
No hosted model endpoint or API key is used. Private inference never provisions
models. Windows Ollama uses port 11435 and the API uses 8001, leaving earlier builds
alone. Use a nonsynced worktree; keep artifacts in ignored `.runtime/vlm-phi/`.

The first paired development comparison failed the accuracy improvement gate.
Both modes require full-page manual review; see [measured results](vlm-validation-2026-12-07.md).

## Install public dependencies and models

Inside `backend/`: `uv sync --frozen --python 3.11`.
Inside `frontend/`: `flutter pub get`, then
`flutter build web --no-pub --no-web-resources-cdn`.

From the root:

```powershell
backend/.venv/Scripts/python.exe scripts/provision_vlm.py --download-runtime
backend/.venv/Scripts/python.exe scripts/run_vlm.py --runtime-only
```

In another terminal:

```powershell
backend/.venv/Scripts/python.exe scripts/provision_vlm.py --model qwen3-vl:8b-instruct-q4_K_M
```

The portable installer pins Ollama 0.40.21, verifying archive SHA256
`fa72024c5efea1161a595d09838e045f2a100feb8ab0c01f4d5b3c9d92c64130`.
It changes no global installation. Ollama verifies content-addressed model blobs;
provisioning records the full model digest, quantization and runtime in
`.runtime/vlm-phi/model-lock.json`. The default thinking tag is intentionally not used.
A 4B comparison needs an explicit separate lock; never silently substitute a model.

## Start, switch modes and stop

```powershell
backend/.venv/Scripts/python.exe scripts/run_vlm.py --mode vlm-direct
```

Open **http://127.0.0.1:8001**. Readiness at `/api/health` reports the actual mode,
model digest, runtime, cloud disablement and optional OCR availability. Failures do
not trigger a cloud or legacy fallback. For cached OCR geometry support:

```powershell
backend/.venv/Scripts/python.exe scripts/run_vlm.py --mode vlm-grounded --ocr-model-dir C:/path/to/verified/ocr-models
```

Required weights are PP-OCRv6 small detection/recognition and the existing classifier.
Missing OCR is visible in readiness/review; visual verification remains available.
The VLM makes PHI decisions in both modes.

Ctrl+C stops only processes created by that launcher. A runtime started in another
terminal remains running until its owning terminal is stopped. An occupied API port
fails without stopping anything. Stop and restart the API to change modes. The
original `run.ps1`/`run.sh` remain the legacy comparator on port 8000.

## Review and export

All VLM results require review. Readings are selected fields, not full transcriptions.
Review highlights identify unclear roles, boundaries, audit findings and omitted areas.
Add mask covers remaining identifiers. Restore area explicitly restores original pixels
in a selected rectangle; this can reveal PHI, and existing manual masks remain opaque.
Unsupported source orientation fails restoration instead of guessing. Edits affect
pixels, not historical automatic field decisions. PNG/ZIP exports use flattened pixels
and neutral filenames. Dates remain visible under `patient-fields-preserve-dates-v1`.

## Privacy and bounds

The dedicated runtime uses `OLLAMA_NO_CLOUD=1`, a separate model cache, one model/
concurrent request, no executable model tools and no request-body logging. Before
each image request the client verifies cloud disablement and locked model/runtime.
It accepts only numeric loopback addresses, bypasses environment proxies, rejects
redirects and embeds PNG bytes rather than URLs. The frontend has local assets and
a same-origin connection policy. Launcher temporary files stay in ignored local storage.

**OS-level outbound-denied validation remains a separate gate.** This Windows session
is not elevated; no firewall rules were changed. `external_egress_verified` remains
false until a scoped test is recorded. Localhost alone is not proof of OS isolation.
Test only this dedicated runtime/backend/browser, allowing loopback and avoiding
unrelated host-wide configuration changes. Do not set the evidence flag manually
without a recorded successful test.

A preliminary local VLM reading supplies fallible page context. Localization requests
use a single image coordinate frame; direct boundaries also check bounded clipped
strokes. OCR geometry remains a separate optional experiment.

Default limits: 9 views, 24 model calls, 48 candidates, 12 detailed verifications,
4 localized OCR attempts, 2 audit repairs, and 16 million supplied image pixels.
The cooperative inference budget is 240 seconds, with 90-second request limits;
decoding/OCR/rendering add overhead. These are not hard process-kill deadlines.
Limit exhaustion stays visible in review. A same-model audit is fallible and never
certifies a page as safe. This is a selected-category experiment, not certified
de-identification. See [the plan](vlm-phi-plan.md) for measurements and open data gates.
