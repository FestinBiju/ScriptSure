# PHI beta 2: build skills and verification

This file is the repository's workflow index. Read it with [AGENTS.md](AGENTS.md)
and the [implementation plan](docs/phi-beta-2-plan.md). The actual reusable Codex
skill is [phi-beta-2](.agents/skills/phi-beta-2/SKILL.md); `skills.md` itself is not
an automatically discovered skill entrypoint. AGENTS.md explicitly routes here.

## Select the workflow

| Work | Workflow in the repository skill | Primary files |
| --- | --- | --- |
| Reproduce failures and compare approaches | Diagnose before tuning | `scripts/evaluate_handwriting.py`, `scripts/evaluation_cases.json`, `docs/split-ocr.md` |
| Recover missed full-page handwriting | Detection and line reconstruction | `backend/app/ocr.py`, `backend/app/handwriting.py`, new geometry/detection/segmentation modules |
| Resolve readings and patient/provider roles | Recognition and document context | `backend/app/handwriting.py`, `backend/app/context.py`, `backend/app/layout.py`, `backend/app/phi.py` |
| Place masks and explain unresolved regions | Masking, integration, and review | `backend/app/pipeline.py`, `backend/app/mask_edges.py`, `backend/app/schemas.py`, `frontend/lib/` |
| Verify readiness | Measure and close a milestone | Backend tests, real-model evaluation, frontend checks, plan evidence ledger |

Geometry, evaluation, detection, segmentation, and document-structure modules now
exist. Candidate and quality modules remain proposed; inspect current interfaces
before adding them. `backend/app/refinement.py` contains legacy ensemble code; the active
loader uses `HandwritingRecognizer` from `handwriting.py`. Do not accidentally
implement the beta in the inactive ensemble path.

## Existing verification commands

Run from `backend/` unless specified otherwise. Install development dependencies
with `uv sync --frozen --python 3.11` when the local environment is absent. A missing
tool or model is an environment limitation to record, not a passing check.

```powershell
uv run pytest -q
uv run ruff check app tests ../scripts
uv run python ../scripts/smoke_test.py
uv run python ../scripts/evaluate_handwriting.py --output ../.runtime/phi-beta-2/legacy-regression
```

During a focused change, first run its relevant test module, such as:

```powershell
uv run pytest -q tests/test_split_ocr.py tests/test_patient_roles.py tests/test_mask_edges.py
```

For an available local TrOCR checkpoint, both real-model scripts accept
`--trocr-model <checkpoint-or-directory>`. The evaluator also accepts
`--no-handwriting`, `--api http://127.0.0.1:8000`, and `--score-existing <directory>`.
The no-handwriting run is a diagnostic ablation, not the current split baseline.
Use unique output directories; preserve the frozen baseline. Pin the same explicit
checkpoint and revision/configuration for paired comparisons. Do not switch from
small to base halfway through a comparison or assume the default checkpoint is
the one previously validated. Model initialization/download can be expensive;
reuse loaded readers and do not rerun full evaluation without a relevant change.

## Beta evaluator

`scripts/evaluate_beta.py` now accepts an `EvaluationCorpus` JSON file validated by
`backend/app/evaluation.py`. It rejects overlapping patient splits and development-
exposed test pages. Run from the repository root, using a new output directory:

```powershell
backend/.venv/Scripts/python.exe scripts/prepare_beta_corpus.py datasets/handwritten_phi_v1 --output .runtime/phi-beta-2/development-corpus.json
backend/.venv/Scripts/python.exe scripts/evaluate_beta.py .runtime/phi-beta-2/development-corpus.json --validate-only
backend/.venv/Scripts/python.exe scripts/evaluate_beta.py .runtime/phi-beta-2/development-corpus.json --pipeline beta --trocr-model backend/.models/trocr-small-handwritten --output .runtime/phi-beta-2/new-beta-run
```

Preparation refuses to overwrite a manifest. It creates a development-only view,
retains original annotations, records missing transcriptions, and applies the
application's date policy during scoring. Run the same corpus with `--pipeline legacy`
and a separate output directory for comparison. The explicit flag overrides the
`OCR_PIPELINE` environment variable. Reports include source/model fingerprints,
configuration, memory, timings, field coverage, preservation damage, review counts,
and processing failures. A processed artifact is not a successful de-identification.

`--diagnostic gold-lines`, `gold-text`, and `gold-phi` isolate the legacy downstream
stages using supplied reference annotations. They are tested with fictional data;
the local real-page corpus has no line/transcription truth. These modes reject
`--pipeline beta` rather than mislabel a reference-input run as a full beta run.
`gold-text` and `gold-phi` do not initialize OCR weights.

For cached TrOCR small, install `uv sync --frozen --extra trocr-small` from `backend/`
and use the environment's Python or `uv run --no-sync` so a later default sync does
not remove its optional `sentencepiece` dependency.

## Frontend and instruction checks

For frontend/API contract or rendering changes, run from `frontend/`:

```powershell
flutter analyze
flutter test
flutter build web --release --no-web-resources-cdn
```

For a skill change, run from the repository root with an available Python that has
PyYAML (the skill-creator validator requires it):

```powershell
python C:/Users/festi/.codex/skills/.system/skill-creator/scripts/quick_validate.py .agents/skills/phi-beta-2
git diff --check
```

## Evidence handling

- Keep local run artifacts under `.runtime/phi-beta-2/<unique-run-id>/` with an
  aggregate metrics report and run manifest. Store sensitive crops/transcriptions
  only locally, with neutral identifiers, outside committed fixtures and logs.
- Record functional checks and real-data evaluation separately in the plan ledger.
  Label a run as measured, historical, provisional, failed, or unavailable.
- Every metric includes its definition and denominator. Unprocessed, unreadable,
  and exhausted-budget pages remain visible in completion and miss statistics;
  they are not successful documents.
- For test or validation data already used in development, record that use and
  obtain a new frozen evaluation partition before making generalization claims.

Historical evidence: [split OCR](docs/split-ocr.md),
[patient/provider correction](docs/patient-provider-fix-2026-10-23.md), and
[earlier refinement](docs/handwriting-refinement-2026-10-23.md).
