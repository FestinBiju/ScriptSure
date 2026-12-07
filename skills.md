# VLM-phi build workflows

Read [AGENTS.md](AGENTS.md), [the plan](docs/vlm-phi-plan.md), and the repository
[vlm-phi skill](.agents/skills/vlm-phi/SKILL.md). The plan owns validation status;
this file owns working commands. Keep earlier research branches separate.

## Implementation map

| Work | Implementation under backend/app/vlm unless noted |
| --- | --- |
| Identity, loopback transport and limits | runtime.py |
| Overview, crops, explicit source transforms | views.py |
| Contextual PHI/role schema and prompts | contracts.py, prompts.py |
| Occurrence and overlap reconciliation | proposals.py |
| OCR support or detailed visual checks | grounding.py, pipeline.py |
| Deterministic opaque original-pixel masks | mask_plan.py |
| Residual/overmask audit and review | pipeline.py, frontend/lib/ |
| Reproducible comparisons | scripts/evaluate_vlm.py, backend/app/evaluation.py |

## Checks

From backend/:

```powershell
uv sync --frozen --python 3.11
uv run --no-sync pytest -q
uv run --no-sync ruff check app tests ../scripts
```

From frontend/:

```powershell
flutter pub get --offline
flutter analyze --no-pub
flutter test --no-pub
flutter build web --no-pub --no-web-resources-cdn
```

Use ordinary flutter pub get once if public packages are not cached. Downloads
are separate from private document processing. Built assets are served locally.

## Provision and run

Follow [local setup](docs/vlm-local-setup.md) for public runtime/model acquisition,
mode selection, local startup and shutdown. The actual VLM launcher is
`scripts/run_vlm.py`, with port 8001. Original launchers retain legacy on port 8000.
Check health for the actual selected mode and exact model; no silent fallback.

## Compare locally

From the root, with the pinned runtime already ready:

```powershell
backend/.venv/Scripts/python.exe scripts/generate_vlm_fixtures.py
backend/.venv/Scripts/python.exe scripts/evaluate_vlm.py .runtime/vlm-phi/fixtures/corpus.json --mode vlm-direct --output .runtime/vlm-phi/evaluation/direct-new
```

Use the identical corpus with --mode legacy and --mode vlm-grounded. Supply
OCR_MODEL_DIR for verified, pre-provisioned OCR weights. --page records an explicit
subset; --max-views 1, --no-context and --no-audit record ablations. Never overwrite old run folders.
The evaluator saves source/model/prompt/policy/input hashes, exact committed mask
bitmaps, flattened outputs, decisions, failures, per-field ink metrics and coverage.
Backend peak RSS excludes Ollama; sampled device-wide VRAM includes other apps.

`scripts/prepare_vlm_corpus.py DATASET --output .runtime/vlm-phi/development-corpus.json`
retains development exposure and does not invent transcription truth. All private
outputs stay in ignored nonsynced storage. Check actual masks on complete pages;
compare strict incomplete fields and damage to preserved ink separately. Count
failures and review workload. Model agreement is not independent ground truth.

## Instruction validation

```powershell
backend/.venv/Scripts/python.exe C:/Users/festi/.codex/skills/.system/skill-creator/scripts/quick_validate.py .agents/skills/vlm-phi
git diff --check
```

Locate that validator on other hosts. Maintain relative links and the plan ledger.
Passing build checks do not close independent-data or OS-egress validation gates.
