# VLM-phi build workflows

Read [AGENTS.md](AGENTS.md) and [the build plan](docs/vlm-phi-plan.md) first.
The discoverable repository skill is [vlm-phi](.agents/skills/vlm-phi/SKILL.md).
This root index is intentionally `skills.md`; it is not itself an automatic skill
entrypoint. Do not substitute the earlier beta's skill or checklist.

## Choose the workflow

| Work | Skill procedure | Existing or planned location |
| --- | --- | --- |
| Freeze comparisons and diagnose failures | Establish the experiment | Existing `scripts/`, new local manifests |
| Configure local model execution | Run locally and verify isolation | Planned `backend/app/vlm/runtime.py` |
| Interpret page context and handwriting | Propose evidence from images | Planned `backend/app/vlm/proposals.py`, versioned prompts |
| Locate PHI and avoid broad masks | Ground and commit masks | Planned `backend/app/vlm/grounding.py`, `mask_plan.py` |
| Integrate review and exports | Integrate with the application | Existing `backend/app/main.py`, `schemas.py`, `frontend/lib/` |
| Measure and close milestones | Compare and record | Planned VLM evaluator and plan evidence ledger |

Planned paths do not exist yet. Create modules when they have working responsibilities.
At this branch's base, `load_pipeline()` uses `LocalOCR`, `PhiDetector`, and
`HandwritingRefiner` from `refinement.py`. The split TrOCR adapter and beta evaluation
modules from later branches are not part of this checkout. Inspect interfaces before
reusing code; isolate any reusable evaluator from the old pipeline's assumptions.

## Existing checks

Run from this worktree's `backend/`, after creating its own environment:

```powershell
uv sync --frozen --python 3.11
uv run --no-sync pytest -q
uv run --no-sync ruff check app tests ../scripts
```

For baseline real-model checks, inspect the existing scripts' `--help` and output
paths first. They initialize the inherited OCR pipeline and are not VLM tests:

```powershell
uv run --no-sync python ../scripts/smoke_test.py
uv run --no-sync python ../scripts/evaluate_handwriting.py --help
```

Record the baseline's actual results afresh. Do not copy the beta branch's test
counts or claim that a mock VLM establishes handwriting accuracy.

For frontend changes, run from `frontend/`:

```powershell
flutter pub get
flutter analyze
flutter test
flutter build web --release --no-web-resources-cdn
```

The inherited launcher still starts the original OCR implementation. A future VLM
launcher must verify the selected mode and checkpoint in readiness and use port 8001.
Do not advertise a VLM launch command until the runtime and selector exist.

## Local model setup and evaluation

Start with a pinned quantized Qwen3-VL-8B-Instruct candidate and a 4B comparison.
The proposed native Windows runtime is Ollama; use a separate local server/process
configuration and verify model support, digest, accelerator use, and offline behavior.
If another runtime is needed, record the reason and pinned version before comparing
results. Downloaded file size is not peak VRAM. Use one page at a time initially and
measure image-token/context overhead before increasing concurrency.

Keep model acquisition separate from private-page inference. Private inputs must
be local bytes/files, never remote image URLs. Test malformed output, out-of-bounds
boxes, crop seams, low-resolution text, unknown roles, timeouts, GPU memory failures,
and unavailable local runtime without silently falling back to cloud or legacy.

When the VLM evaluator exists, document its executable commands here. Its required
contract is identical corpus/policy across legacy, direct VLM, and grounded VLM;
immutable outputs; source/model/prompt hashes; per-page coverage and failure records;
and separate PHI leakage and clinical preservation scores. Run focused ablations
only when needed to attribute a change. Keep all failed/unreadable pages in accounting.

## Instruction validation

From the worktree root, with Python and PyYAML available, validate the repository skill:

```powershell
python C:/Users/festi/.codex/skills/.system/skill-creator/scripts/quick_validate.py .agents/skills/vlm-phi
git diff --check
```

The validator path is specific to this host; locate the installed skill-creator
validator on other machines. Check relative Markdown links, code fences, and the
branch base as well. Instruction-only edits do not require downloading models or
running unrelated application tests.
