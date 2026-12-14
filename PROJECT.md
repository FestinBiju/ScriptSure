# Project Documentation

> Living technical reference for the repository. This file describes the verified codebase on branch `feature/frontend-arjun` (branched from `origin/PHI-mask` at `5405457`).
> Initially populated from a full read-only source audit on 2026-12-14. Update the relevant sections whenever the project structure or behavior changes.

## 1. Project Overview
- **Project name:** ScriptSure (Flutter package `phi_mask`; FastAPI title `ScriptSure API`)
- **Purpose:** Local OCR and patient Protected Health Information (PHI) redaction for English medical document images (printed, handwritten, and mixed). Users upload single images or batches, inspect masked PNGs alongside extracted/masked text and handwriting review suggestions, optionally paint additional manual black rectangles, and export flattened PNGs or a ZIP archive.
- **Current status:** Local MVP without authentication, database storage, or cloud inference. Under the active policy, `DATE` entities (including DOB) are intentionally kept visible, while patient/relative/employer `NAME`, `GEOGRAPHIC` (street/city/county/postal), `PHONE`, `SSN`, and `IDENTIFIER` are redacted. **React frontend added (2026-12-14):** Separate `frontend-react/` (Vite + React + TypeScript) created on `feature/frontend-arjun` to run against the existing FastAPI backend, while preserving the original Flutter `frontend/` directory untouched.
- **Primary users:** Local reviewers and contributors redacting medical document images on a workstation.
- **Main technologies:**
  - **React Frontend (`frontend-react/`):** React `18.3.1`, TypeScript `5.7.2`, Vite `6.4.6`, `motion ^15.0.2`, `jszip ^3.10.1`, `lucide-react ^0.475.0`, bundled local optical fallbacks (`@fontsource/ibm-plex-sans`, `@fontsource/ibm-plex-mono`); checks: `tsc`, `eslint`, `vitest` + `@testing-library/react`.
  - **Flutter Frontend (`frontend/`, preserved baseline):** Flutter Web (Dart SDK `^3.11.4`, Material 3), `http ^1.6.0`, `file_picker ^13.1.0`, `web ^1.1.1`, `archive ^4.5.2`, `cupertino_icons ^1.0.8`, `flutter_lints ^6.0.0`.
  - **Backend (read-only for frontend contributor):** Python `>=3.11,<3.14` (`uv`), FastAPI `0.161.1`, Uvicorn `0.54.0`, `python-multipart 0.0.32`, RapidOCR `3.10.0` (PP-OCRv6 + optional PP-OCRv5 EN refiner), ONNX Runtime `1.31.0`, Pillow `13.0.0`, NumPy `2.4.6`, OpenCV headless `5.0.0.93`, spaCy `3.8.16` (`en_core_web_sm 3.8.0`), `phonenumbers 9.0.41`; dev tools: `pytest 9.1.1`, `ruff 0.17.2`, `httpx 0.28.1`.
- **Repository:** `https://github.com/FestinBiju/ScriptSure/`
- **Frontend working branch:** `feature/frontend-arjun` (base: `origin/PHI-mask` at `54054576fb379f52113656f6f7c7ff59c4491041`)

## 2. Architecture at a Glance

ScriptSure is a two-tier local web application:
- In production/local single-server mode (`run.ps1` / `run.sh`), FastAPI serves both the `/api/*` endpoints and the compiled Flutter web bundle from `frontend/build/web` at `/` (`Settings.web_dir`).
- In development mode, the Flutter web dev server (`127.0.0.1:8080`) communicates over CORS with FastAPI (`127.0.0.1:8000`) using compile-time `--dart-define=API_BASE_URL=http://127.0.0.1:8000`.
- All OCR, NER, masking, and manual pixel redactions execute locally (backend on CPU; manual redactions in browser canvas/UI codec). No database or external inference API is used.

```mermaid
flowchart TD
    User["User (Browser)"] --> UI["Flutter Web UI (frontend/lib/main.dart)"]
    UI -->|"GET /api/health (every 5s)"| API["FastAPI App (backend/app/main.py)"]
    UI -->|"POST /api/process (1 file per request)"| API
    UI -->|"Manual drag mask (applyPixelMask)"| Editor["Browser Image Editor (frontend/lib/image_editor.dart)"]
    UI -->|"PNG / ZIP export (downloadBytes)"| Download["Web Blob Downloader (frontend/lib/download_web.dart)"]
    API --> Pipeline["Pipeline.process (backend/app/pipeline.py)"]
    Pipeline --> Decode["decode_image (EXIF + RGBA->RGB white flatten)"]
    Pipeline --> OCR["LocalOCR (backend/app/ocr.py, RapidOCR PP-OCRv6)"]
    Pipeline --> PHI["PhiDetector (backend/app/phi.py + context.py, spaCy + rules)"]
    Pipeline --> Redact["redact + preserve_neighbouring_ink (mask_edges.py)"]
    Pipeline --> Refine["HandwritingRefiner (refinement.py, 3-model crop consensus)"]
    API -->|"StaticFiles at / (when frontend/build/web exists)"| UI
```

## 3. Repository Structure

| Path | Type | Responsibility | Important dependencies / callers | Change sensitivity |
|---|---|---|---|---|
| `.gitignore` | Config file | Ignores `.venv/`, caches, `.env*`, `.models/`, `.runtime/`, `frontend/build/`, `frontend/.dart_tool/`, `datasets/` | Git | High (shared tooling) |
| `AGENTS.md` | Docs / governance | Persistent AI agent workflow, boundaries, and reporting rules | AI assistants | Docs only (frontend pack) |
| `FRONTEND_SCOPE.md` | Docs / governance | Hard allowlist/denylist and stop conditions for frontend work | AI assistants | Docs only (frontend pack) |
| `FRONTEND_SKILLS.md` | Docs / tooling | Installed Antigravity frontend Agent Skills registry, verification, and security notes | AI assistants / `.agents/skills/` | Docs only (frontend pack) |
| `DESIGN_REFERENCE_ANALYSIS.md` | Docs / design | Inspected visual audit of the 4 Pinterest reference directions and cohesive synthesis strategy | `FRONTEND_DESIGN_SYSTEM.md`, `frontend-react/src/` | Docs only (frontend pack) |
| `FRONTEND_DESIGN_SYSTEM.md` | Docs / design | Apple HIG design philosophy, semantic Light/Dark tokens, Liquid Glass rules, and QA checklist | `frontend-react/src/styles.css`, AI assistants | Docs only (frontend pack) |
| `FRONTEND_IMPLEMENTATION.md` | Docs / design | Component architecture and token/motion breakdown of the Apple Design rebuild | `frontend-react/src/`, AI assistants | Docs only (frontend pack) |
| `.agents/skills/` | Skills bundle | 6 project-local Antigravity skills (`apple-design`, `frontend-design`, `ui-ux-pro-max`, `vercel-react-best-practices`, `web-design-guidelines`, `vercel-composition-patterns`) | Antigravity CLI (`agy 1.5.30`) | Frontend tooling |
| `skills-lock.json` | Lockfile | Upstream GitHub source + SHA-256 hashes for installed `.agents/skills/` | `npx skills` | Frontend tooling |
| `PROJECT.md` | Docs / reference | Living technical reference for the codebase | Contributors / AI assistants | Docs only (frontend pack) |
| `CHANGELOG.md` | Docs / log | Append-only history of inspections, setup, UI changes, checks | Contributors / AI assistants | Docs only (frontend pack) |
| `README.md` | Docs | Project overview, local run/dev commands, API summary, verification, data limits | Contributors / users | Medium (shared root doc; ask before editing) |
| `run.ps1` | Script | Windows launcher: builds Flutter web (`-SkipBuild` optional), syncs backend, runs Uvicorn on port 8000 | `flutter`, `uv`, `backend/app/main.py` | High (shared launcher) |
| `run.sh` | Script | POSIX launcher: builds Flutter web, syncs backend, execs Uvicorn | `flutter`, `uv`, `backend/app/main.py` | High (shared launcher) |
| `frontend-react/` | Directory | Separate React + Vite + TypeScript SPA frontend (`127.0.0.1:8080` with `/api` proxy to `:8000`) | React, Vite, JSZip, Lucide, Vitest | Frontend-owned |
| `frontend-react/src/` | Directory | React source (`App.tsx`, `api.ts`, `types.ts`, `download.ts`, `imageEditor.ts`, `styles.css`, `components/`, `test/`) | FastAPI `/api/health`, `/api/process` | Frontend-owned |
| `frontend-react/public/` | Directory | Static assets (`example.png` copied from `frontend/assets/example.png`, `favicon.png`) | `App.tsx`, `index.html` | Frontend-owned |
| `frontend-react/package.json` | Manifest | npm scripts (`dev`, `build`, `lint`, `typecheck`, `test`) and React/Vite dependencies | `npm` | Frontend-owned |
| `frontend/` | Directory | Preserved Flutter Web application, tests, web shell, and assets | Dart/Flutter SDK | Frontend-owned (preserved baseline) |
| `frontend/lib/` | Directory | Dart application source (`main.dart`, `api.dart`, `models.dart`, `image_editor.dart`, `download*.dart`) | `pubspec.yaml` packages | Frontend-owned |
| `frontend/test/` | Directory | Flutter widget and unit tests (`auto_processing_test.dart`, `workspace_test.dart`) | `flutter_test`, `http/testing.dart` | Frontend-owned |
| `frontend/web/` | Directory | Web entrypoint HTML, PWA `manifest.json`, favicon, and app icons | `flutter build web` | Frontend-owned |
| `frontend/assets/example.png` | Binary asset | Bundled fictional medical note fixture (`1400x1550`) used by "Try an example" | `main.dart`, `scripts/smoke_test.py` | Medium (referenced by `scripts/smoke_test.py`) |
| `frontend/pubspec.yaml` | Manifest | Flutter package metadata (`phi_mask`), Dart SDK constraint, dependencies, assets | `flutter pub get` | Medium (do not upgrade dependencies arbitrarily) |
| `frontend/pubspec.lock` | Lockfile | Pinned transitive Dart package versions (`11.7 KB`) | `flutter pub get` | Medium (do not alter without cause) |
| `frontend/analysis_options.yaml` | Config | Dart static analyzer rules (`include: package:flutter_lints/flutter.yaml`) | `flutter analyze` | Frontend tooling |
| `frontend/.metadata` | Generated config | Flutter project/migration metadata | Flutter CLI | Low (tooling-managed) |
| `frontend/.gitignore` | Config | Ignores `.dart_tool/`, `/build/`, IDE files, coverage | Git | Frontend tooling |
| `backend/` | Directory | FastAPI backend, OCR/NER/masking pipeline, and pytest suite | Python/uv | **Backend-owned (Read-only)** |
| `backend/app/` | Directory | Backend Python package (`main.py`, `config.py`, `schemas.py`, `ocr.py`, `phi.py`, `context.py`, `mask_edges.py`, `pipeline.py`, `refinement.py`) | RapidOCR, ONNX Runtime, spaCy, OpenCV, Pillow | **Backend-owned (Read-only)** |
| `backend/tests/` | Directory | Pytest backend test suite (`conftest.py` + 7 test modules) | `pytest`, `fastapi.testclient` | **Backend-owned (Read-only)** |
| `backend/pyproject.toml` | Manifest | Python `>=3.11,<3.14` dependencies, pytest and ruff configuration | `uv` | **Backend-owned (Read-only)** |
| `backend/uv.lock` | Lockfile | Pinned backend dependency graph (`243.8 KB`) | `uv sync --frozen` | **Backend-owned (Read-only)** |
| `backend/Dockerfile` | Infra | Backend-only container build preloading models into `/app/models` | Docker, `uv` | **Backend-owned (Read-only)** |
| `backend/.dockerignore` | Config | Excludes `.venv`, `.models`, tests, caches from Docker context | Docker | **Backend-owned (Read-only)** |
| `scripts/` | Directory | Local smoke test, fixture generator, handwriting evaluation, dataset builder | `backend` venv, `frontend/assets/example.png` | **Backend / evaluation tooling (Read-only)** |
| `docs/` | Directory | Historical evaluation and design reports from 2026-10-23 | Maintainers | **Read-only historical docs** |

## 4. File-by-File Reference

### Root & Launchers
- **`.gitignore`**
  - Purpose: Keeps local virtualenvs, `.models/`, `.runtime/`, `datasets/`, `.env*`, and `frontend/build/` out of Git.
  - Ownership / Editable: Shared tooling — **Do not edit** without owner approval.
- **`README.md`**
  - Purpose: Documents prerequisites, local run/dev commands, OCR/NER/masking/refinement behavior, env vars, REST API contract, verification commands, and data limits.
  - Ownership / Editable: Shared root documentation — **Ask owner** before editing.
- **`run.ps1`** & **`run.sh`**
  - Purpose: Build Flutter web (`flutter pub get` + `flutter build web --release --no-web-resources-cdn`, skippable via `-SkipBuild` in `run.ps1`), sync backend (`uv sync --frozen --no-dev --python 3.11`), and launch `uvicorn app.main:app` on `127.0.0.1:8000` (or `$Port`/`$PORT`).
  - Ownership / Editable: Shared launchers — **Do not edit** without owner approval.

### React Frontend (`frontend-react/`)
- **`frontend-react/package.json`**, **`package-lock.json`**, **`vite.config.ts`**, **`eslint.config.js`**, **`tsconfig*.json`**, **`.gitignore`**, **`index.html`**
  - Purpose: Vite + React + TypeScript configuration, ESLint flat config, Vitest (`jsdom`) setup, Light/Dark `<meta name="theme-color">` media rules, and dev server on `127.0.0.1:8080` proxying `/api` to `http://127.0.0.1:8000`.
  - Ownership / Editable: **Frontend** — **May edit**.
- **`frontend-react/src/App.tsx`** & **`frontend-react/src/main.tsx`** & **`frontend-react/src/styles.css`**
  - Purpose: Rebuilt around the Apple HIG + Liquid Glass visual system: wraps the app in `<MotionConfig reducedMotion="user">`, embeds a shared Chromium-gated `#liquid-refraction` SVG filter, manages `light`/`dark` `[data-theme]` state, polls `GET /api/health`, drives the sequential `POST /api/process` queue, tracks client `maskHistory` undo stacks, bundles `@fontsource/ibm-plex-sans` + `@fontsource/ibm-plex-mono` behind the OS SF Pro/SF Mono stack, and defines all Apple Light/Dark semantic tokens (`tokens.css` lineage) + `prefers-*` accessibility rules. Accepts optional `api?: PhiApiClient` for tests.
  - Ownership / Editable: **Frontend** — **May edit**.
- **`frontend-react/src/components/TopBar.tsx`**, **`IntakeWorkspace.tsx`**, **`BatchSidebar.tsx`**
  - Purpose: `TopBar` (sticky scroll-condensing Liquid Glass header + edge scrim, squircle mark, intake anchor pills or spring-animated `01 Queue`/`02 Redact`/`03 Review` segmented progress stepper, Light/Dark toggle, `On-device` telemetry pill, `/api/health` badge with retry); `IntakeWorkspace` (Apple product hero with interactive dropzone tray, macOS Preview `/example.png` specimen frame + 2.4x pointer loupe + dark optical glass `Process sample` HUD, 3-tile darkroom Bento grid, transcript preview split + iOS grouped policy list, launch bar, and footer); `BatchSidebar` (frosted queue list with `ArrowUp`/`ArrowDown` navigation, retry, ZIP download, clear, and spring progress fill).
  - Ownership / Editable: **Frontend** — **May edit**.
- **`frontend-react/src/api.ts`** & **`frontend-react/src/types.ts`**
  - Purpose: `PhiApi` REST client (`GET /api/health` including `model`, `POST /api/process` multipart `files`, `8s` / `180s` timeouts, `VITE_API_BASE_URL` optional override) and TypeScript interfaces matching backend `DocumentResult` (`regions`, `raw_extracted_text`, `low_confidence_lines`, `entities`, `handwriting_reviews`, `warnings`).
  - Ownership / Editable: **Frontend** — **May edit client handling; keep backend contracts unchanged**.
- **`frontend-react/src/imageEditor.ts`** & **`frontend-react/src/components/MaskImage.tsx`**
  - Purpose: Pointer-drag and keyboard-box (`Arrows`, `Alt+Arrows`, `Enter`, `Escape`) manual redaction overlay (`MaskImage`) with live pixel dimension readout, optional `Mask bounds` (`word` vs `line`) hover-inspectable overlay, `Fit`/`100%` zoom scaling, and offscreen HTML5 `<canvas>` `applyPixelMask` flattening black rectangles into PNG bytes.
  - Ownership / Editable: **Frontend** — **May edit**.
- **`frontend-react/src/components/ResultView.tsx`**, **`InspectorPanel.tsx`**, **`HandwritingReviewList.tsx`**
  - Purpose: Elevated Apple document viewer (`ResultView`) framing the neutral darkroom inspection well with an origin-anchored policy popover, translucent `glass-hud` manual masking banner, and export footer paired with `InspectorPanel` (`layoutId` spring-animated Apple Segmented Control between `Detected PHI` / `Full text` / `Masked text`, category filter pills, grouped entity rows, `Copy text` toolbar, `[TOKEN]` blackout badges, and Motion-animated collapsible `Check handwriting` panel hidden on `Masked text`).
  - Ownership / Editable: **Frontend** — **May edit**.
- **`frontend-react/src/download.ts`**
  - Purpose: Neutral PNG export (`document-XXX-masked.png`) and client-side ZIP export (`masked-documents.zip` via `jszip`).
  - Ownership / Editable: **Frontend** — **May edit**.
- **`frontend/assets/example.png`** -> **`frontend-react/public/example.png`** & **`favicon.png`**
  - Purpose: Copied static assets for the React frontend so `frontend/assets/example.png` stays untouched.
  - Ownership / Editable: **Frontend** — **May edit**.
- **`frontend-react/src/test/setup.ts`**, **`api.test.ts`**, **`App.test.tsx`**
  - Purpose: Vitest + Testing Library unit and component tests (`12` passing tests covering API parsing/errors, sequential queue, health-wait, retry, validation, example loading, `Mask bounds` overlay, `Escape` key handling, manual mask + undo, and `Masked text` tab behavior).
  - Ownership / Editable: **Frontend** — **May edit**.

### Frontend (`frontend/` — Preserved Flutter Baseline)
- **`frontend/lib/main.dart`** (`955` lines)
  - Purpose: Application entry point, Material 3 theme, top-level `Workspace` state machine, upload/batch queue orchestration, result viewer, handwriting review display, and shared UI primitives.
  - Exports / Symbols: `main()`, `PhiMaskApp`, `Workspace`, `ResultView`, `HandwritingReviewList`, `DocumentRow`, `Surface`, `MessageBox`, `StepLabel`, `HealthLabel`, plus color constants (`ink`, `teal`, `muted`, `border`, `paper`).
  - Dependencies / Callers: Imports `api.dart`, `download.dart`, `image_editor.dart`, `models.dart`, `archive`, `file_picker`. Imported by `frontend/test/auto_processing_test.dart` and `frontend/test/workspace_test.dart`.
  - Behavior affected if edited: App theme, layout/responsiveness, file selection limits, health polling, sequential processing loop, text tabs, ZIP/PNG export triggers, and warning presentation.
  - Ownership / Editable: **Frontend** — **May edit**.
- **`frontend/lib/api.dart`** (`74` lines)
  - Purpose: HTTP REST client for backend health checks and single-document `/api/process` multipart uploads.
  - Exports / Symbols: `ApiException`, `PhiApi` (`endpoint`, `health`, `process`, `close`). Reads compile-time `String.fromEnvironment('API_BASE_URL')`.
  - Dependencies / Callers: `http`, `models.dart`. Used by `Workspace` in `main.dart` and mocked/tested in `auto_processing_test.dart` and `workspace_test.dart`.
  - Behavior affected if edited: API endpoint URL resolution, request timeouts (`8s` health, `3m` process), multipart field name (`files`), response parsing, and user-facing network/timeout error messages. (Must stay aligned with backend contract in `backend/app/main.py` and `schemas.py`.)
  - Ownership / Editable: **Frontend** (API-contract-sensitive) — **May edit client handling, must not alter expected backend contract**.
- **`frontend/lib/models.dart`** (`95` lines)
  - Purpose: Client-side data models and JSON deserializers matching backend `DocumentResult` responses.
  - Exports / Symbols: `UploadStatus` (`queued`, `processing`, `complete`, `error`), `UploadDocument`, `PhiEntity` (maps `NAME`, `GEOGRAPHIC`, `DATE`, `PHONE`, `SSN`, `IDENTIFIER` to display labels), `MaskResult` (decodes `masked_image_base64`, tracks mutable `image` and `manualMasks`), `HandwritingReview`.
  - Dependencies / Callers: `dart:convert`, `dart:typed_data`. Used by `api.dart`, `main.dart`, and both test files.
  - Behavior affected if edited: JSON field mapping from backend responses and UI state representation.
  - Ownership / Editable: **Frontend** (mirrors backend JSON schema) — **May edit presentation helpers; keep JSON keys aligned with backend**.
- **`frontend/lib/image_editor.dart`** (`134` lines)
  - Purpose: Interactive manual mask drawing widget and client-side PNG pixel redaction helper.
  - Exports / Symbols: `applyPixelMask(Uint8List bytes, Rect normalized)`, `MaskImage` (`StatefulWidget`).
  - Dependencies / Callers: `dart:ui`, `flutter/material.dart`. Used by `ResultView` in `main.dart` and tested in `workspace_test.dart`.
  - Behavior affected if edited: Drag-to-draw rectangle gesture, normalized-to-pixel rounding (`floor`/`ceil`), opaque black flattening (`isAntiAlias = false`), and minimum `2px` drag threshold.
  - Ownership / Editable: **Frontend** — **May edit**.
- **`frontend/lib/download.dart`**, **`frontend/lib/download_stub.dart`**, **`frontend/lib/download_web.dart`**
  - Purpose: Conditional-import browser download helper (`downloadBytes(Uint8List, String filename, String mimeType)`). Stub throws `UnsupportedError` on non-web VM targets; web implementation creates a `web.Blob` object URL, clicks a hidden `<a>` download element, and revokes the URL after `30s`.
  - Dependencies / Callers: `package:web/web.dart` (in `download_web.dart`). Called by `main.dart` (`downloadAll` and single-image `onDownload`).
  - Behavior affected if edited: PNG/ZIP download behavior in browser and VM test compilation.
  - Ownership / Editable: **Frontend** — **May edit**.
- **`frontend/web/index.html`**, **`frontend/web/manifest.json`**, **`frontend/web/favicon.png`**, **`frontend/web/icons/*.png`**
  - Purpose: Flutter Web HTML shell (`<title>ScriptSure</title>`, `flutter_bootstrap.js`), PWA manifest (`#F6F8F8` background, `#16756C` theme color), and app icons.
  - Ownership / Editable: **Frontend** — **May edit** (keep `flutter_bootstrap.js` loader intact).
- **`frontend/assets/example.png`**
  - Purpose: Bundled fictional clinical visit note image (`1400x1550`) loaded by "Try an example" and verified by `scripts/smoke_test.py`.
  - Ownership / Editable: **Shared fixture** — **Avoid editing** unless coordinating with `scripts/smoke_test.py`.
- **`frontend/test/auto_processing_test.dart`** (`255` lines) & **`frontend/test/workspace_test.dart`** (`135` lines)
  - Purpose: Widget and unit tests covering auto-queueing, health-status waiting, partial-batch failure & retry, client-side size rejection, bundled example auto-processing, `HandwritingReviewList` rendering, mobile width (`390x844`) layout, `ApiException` error surfacing, and `applyPixelMask` pixel destruction.
  - Ownership / Editable: **Frontend** — **May edit and expand**.
- **`frontend/pubspec.yaml`**, **`frontend/pubspec.lock`**, **`frontend/analysis_options.yaml`**, **`frontend/.metadata`**, **`frontend/.gitignore`**
  - Purpose: Package manifest, lockfile, lint rules (`flutter_lints`), Flutter CLI metadata, and gitignore.
  - Ownership / Editable: **Frontend tooling** — `analysis_options.yaml` and `pubspec.yaml` may be edited only per `FRONTEND_SCOPE.md` rules (no unnecessary dependency/lockfile churn).

### Backend (`backend/` — **Read-only; Do NOT Edit**)
- **`backend/app/main.py`** (`152` lines)
  - Purpose: FastAPI factory `create_app`, module-level `app`, `RequestLimitMiddleware` (checks both `content-length` and streamed bytes up to `80 MB`), CORS middleware, privacy headers middleware (`Cache-Control: no-store`, `X-Content-Type-Options: nosniff`, `Referrer-Policy: no-referrer`), lifespan model loading, `GET /api/health`, `POST /api/process`, and optional static mounting of `frontend/build/web` at `/`.
  - Ownership / Editable: **Backend** — **Do NOT edit**.
- **`backend/app/config.py`** (`33` lines)
  - Purpose: Frozen `Settings` dataclass reading `OCR_REFINE_HANDWRITING`, `OCR_MODEL_SIZE`, `OCR_MODEL_DIR`, `OCR_THREADS`, `CORS_ORIGINS`, and upload/pixel/confidence limits.
  - Ownership / Editable: **Backend** — **Do NOT edit**.
- **`backend/app/schemas.py`** (`73` lines)
  - Purpose: Dataclasses (`Word`, `Line`) and Pydantic response schemas (`Entity`, `Region`, `HandwritingReview`, `DocumentResult`, `BatchResponse`, `PhiKind`).
  - Ownership / Editable: **Backend / API Contract** — **Do NOT edit**.
- **`backend/app/ocr.py`** (`90` lines)
  - Purpose: `LocalOCR` wrapping RapidOCR PP-OCRv6 (`small`/`medium`/`tiny`) with `threading.Lock`, warmup pass, and `align_words` exact-substring offset matching.
  - Ownership / Editable: **Backend** — **Do NOT edit**.
- **`backend/app/phi.py`** (`419` lines)
  - Purpose: `PhiDetector` combining form-layout cues, regex field/pattern matching, `phonenumbers` (`US`, `IN`), per-line spaCy `en_core_web_sm` NER, clinical/provider exclusions, repeated-name/location propagation, date span subtraction (retaining dates under current policy), `merge_entities`, and `masked_text`.
  - Ownership / Editable: **Backend** — **Do NOT edit**.
- **`backend/app/context.py`** (`166` lines)
  - Purpose: `rows_for`, `form_name_spans` (positional label-to-name matching for printed labels like `Mr./Mrs.`), and `provider_spans` (explicit clinician/clinic block detection and propagation stopping at patient cues/gaps).
  - Ownership / Editable: **Backend** — **Do NOT edit**.
- **`backend/app/mask_edges.py`** (`98` lines)
  - Purpose: `preserve_neighbouring_ink` using OpenCV connected components to notch out descending/ascending clinical ink strokes anchored to adjacent non-PHI lines while keeping sensitive/ambiguous strokes masked.
  - Ownership / Editable: **Backend** — **Do NOT edit**.
- **`backend/app/pipeline.py`** (`244` lines)
  - Purpose: `decode_image` (format/frame/pixel validation, EXIF transpose, white-background alpha flatten), `join_lines`, `padded_box`, `protect_adjacent_words`, `redact` (union-based opaque black masking + metadata-stripped PNG base64 encoding + line-level fallback when words are unaligned), `Pipeline.process`, and `load_pipeline`.
  - Ownership / Editable: **Backend** — **Do NOT edit**.
- **`backend/app/refinement.py`** (`296` lines)
  - Purpose: `HandwritingRefiner` second-pass crop re-reading (`targets_for`, `variants`, `select_reading`, `apply_readings`, `date_readings`) across PP-OCRv6 base, PP-OCRv6 secondary, and PP-OCRv5 mobile EN on up to 8 uncertain name/date fields. Never changes image mask coordinates.
  - Ownership / Editable: **Backend** — **Do NOT edit**.
- **`backend/pyproject.toml`**, **`backend/uv.lock`**, **`backend/Dockerfile`**, **`backend/.dockerignore`**, **`backend/tests/*`**
  - Purpose: Backend dependencies, pytest/ruff config, container image definition, and 7 pytest test files (`test_api.py`, `test_date_policy.py`, `test_mask_edges.py`, `test_patient_roles.py`, `test_phi.py`, `test_pipeline.py`, `test_refinement.py`) + `conftest.py`.
  - Ownership / Editable: **Backend** — **Do NOT edit**.

### Scripts & Documentation (`scripts/`, `docs/`)
- **`scripts/smoke_test.py`**, **`scripts/generate_example.py`**, **`scripts/evaluate_handwriting.py`**, **`scripts/evaluation_cases.json`**, **`scripts/build_supervised_dataset.py`**
  - Purpose: Real-model smoke test against `frontend/assets/example.png`, synthetic fixture generator, live/local pixel evaluation harness (`evaluation_cases.json` + synthetic cases), and offline COCO/mask dataset builder.
  - Ownership / Editable: **Backend / Evaluation tooling** — **Do NOT edit**.
- **`docs/evaluation-2026-10-23.md`**, **`docs/patient-provider-fix-2026-10-23.md`**, **`docs/handwriting-refinement-2026-10-23.md`**
  - Purpose: Historical evaluation reports and architecture change records.
  - Ownership / Editable: **Historical docs** — **Do NOT edit**.

## 5. Frontend

- **Framework & Language:** Flutter Web (Material 3, `useMaterial3: true`), Dart SDK `^3.11.4`, package `phi_mask` `1.0.0+1`.
- **Entry Point & Routing:** `frontend/lib/main.dart` -> `PhiMaskApp` -> `home: Workspace()`. Single-page application with no named routes or URL navigation.
- **Page / Screen Inventory:**
  - Single `Workspace` screen containing:
    1. Header (`ScriptSure` + subtitle) and 3-step progress indicator (`StepLabel`: `1 Upload images`, `2 Extract & mask`, `3 Review & download`).
    2. Upload & Queue card (`Surface`): `Choose images` / `Add images`, `Try an example` (when empty), processing counter, `Retry failed images`, `Download all (N)` (when `completed > 1`), `Clear`, `HealthLabel`, `notice` `MessageBox`, and `DocumentRow` list.
    3. Active `LinearProgressIndicator` (while `processing`), error `MessageBox` (when active document failed), and `ResultView`.
    4. `ResultView`: `Masked image` panel (`Add mask`/`Done adding masks` toggle, `MaskImage`, `Download image`, manual mask counter) and `Extracted information` panel (PHI count & seconds, `ChoiceChip` tabs for `Detected PHI`, `Full text`, `Masked text`, `HandwritingReviewList` expansion tile, and backend `warnings`).
- **Component Hierarchy:**
  - `PhiMaskApp` -> `Workspace` -> `StepLabel`, `Surface`, `HealthLabel`, `MessageBox`, `DocumentRow`, `ResultView` -> `MaskImage`, `HandwritingReviewList`, `MessageBox`.
- **Styling System & Conventions:**
  - Defined in `PhiMaskApp` (`ThemeData`) and top-level constants in `main.dart`: `ink = #1D3438`, `teal = #16756C`, `muted = #627477`, `border = #DFE6E6`, `paper = #F6F8F8`.
  - `fontFamily: 'Arial'` (system font fallback; no custom font assets bundled on this branch).
  - Max content width `1120px`; `ResultView` uses `LayoutBuilder` (`> 800px` renders 6:4 `Row`, `<= 800px` stacks `Column`).
- **State Management & Form Handling:**
  - Plain Flutter `StatefulWidget` (`_WorkspaceState`, `_ResultViewState`, `_MaskImageState`). No external state library.
  - Client-side upload constraints in `chooseFiles()`: max `20` documents, max `15 MB` per file, max `80 MB` cumulative batch bytes, extensions `png`, `jpg`, `jpeg`, `webp`.
  - Automatic sequential processing: `checkHealth()` polls `/api/health` every `5s`; whenever `health == 'ready'` and queued items exist (and not `processing`, `picking`, or `savingMask`), `processDocuments()` sends queued items one by one to `POST /api/process`.
- **UI States:**
  - Health: `checking` ("Connecting to backend…"), `loading` ("Loading OCR models…"), `error` ("Model setup failed" + retry icon), `offline` ("Backend unavailable" + retry icon), `ready` (banner hidden).
  - Document rows: `queued`, `processing`, `complete` ("Processed"), `error` ("Failed").
  - Results: empty entities message, empty text fallback ("No readable text was found."), manual mask note on `Masked text` tab, and `HandwritingReviewList` hidden on `Masked text` tab to avoid leaking unmasked name suggestions there.
- **Accessibility Conventions:**
  - `MaskImage` sets `semanticLabel: 'Document with detected patient information masked'`.
  - `SelectableText` used for extracted PHI values, full/masked text, and handwriting readings.
  - `IconButton` tooltips on remove (`'Remove image'`) and retry (`'Retry connection'`).
  - Note: Color contrast, keyboard navigation for manual mask drawing, and focus management have not been formally audited yet (**Needs verification**).
- **Frontend Commands (from `README.md` / `run.ps1`, not yet run on this branch):**
  - Install: `flutter pub get` (inside `frontend/`)
  - Analyze: `flutter analyze`
  - Test: `flutter test`
  - Dev run: `flutter run -d web-server --web-hostname 127.0.0.1 --web-port 8080 --dart-define=API_BASE_URL=http://127.0.0.1:8000`
  - Production build: `flutter build web --release --no-web-resources-cdn`

## 6. Backend and Integration Reference (Read-only for frontend contributor)

- **Backend Framework & Entry Point:** FastAPI (`backend/app/main.py:app` / `create_app`), served by Uvicorn.
- **Endpoints:**
  - `GET /api/health`
    - Response JSON: `{"status": "ready" | "loading" | "error", "model": str, "language": "English", "max_files": 20, "max_file_bytes": 15728640}`.
    - HTTP status: `200` when `ready` or `loading`; `503` when `model_error` is true.
  - `POST /api/process`
    - Request: `multipart/form-data` with field name `files` (one or more files; no other form fields allowed).
    - Response (`200`, `BatchResponse`): `{"documents": [DocumentResult, ...], "model": str}`.
    - `DocumentResult`: `id`, `filename`, `status` (`"completed" | "needs_review" | "error"`), `error` (`str | null`), `extracted_text`, `raw_extracted_text`, `handwriting_reviews` (`[{kind: "NAME"|"DATE", original, reading, alternatives, applied, reason}]`), `masked_text`, `entities` (`[{kind, text, start, end, source}]`), `regions` (`[{kind, box: [x0,y0,x1,y1], scope: "word"|"line"}]`), `masked_image_base64` (`str | null`), `width`, `height`, `processing_ms`, `low_confidence_lines`, `warnings` (`list[str]`).
    - Error codes: `400` (exceeding `max_files=20` in Starlette form parser), `413` (`> 80 MB` request), `415` (non-multipart content-type), `422` (missing/non-file `files` or extra form fields), `429` (semaphore capacity `2` busy), `503` (pipeline not initialized). Per-image failures (`> 15 MB`, `> 24 MP`, non-PNG/JPEG/WebP, animated images, or processing error) return HTTP `200` with `DocumentResult.status == "error"` and `error` text.
  - `GET /` (optional): Serves `frontend/build/web` if directory exists at startup.
- **Data Models & Categories:**
  - `PhiKind`: `"NAME" | "GEOGRAPHIC" | "DATE" | "PHONE" | "SSN" | "IDENTIFIER"`. Under current policy, `"DATE"` is stripped before returning `entities`/`masked_text` and only appears in `handwriting_reviews` (as `"DATE"` kept visible).
- **Authentication:** None (local loopback MVP).
- **Backend Environment Variable Names (no secrets used):**
  - `OCR_MODEL_SIZE` (default `small`; `small`, `medium`, `tiny`)
  - `OCR_REFINE_HANDWRITING` (default `1`; `0`/`false`/`no` disables)
  - `OCR_MODEL_DIR` (default `backend/.models`)
  - `OCR_THREADS` (default `4`)
  - `CORS_ORIGINS` (default `http://localhost:8080,http://127.0.0.1:8080`)
- **Frontend Integration Points:**
  - `PhiApi.health()` polls `/api/health` (`8s` timeout).
  - `PhiApi.process(doc)` sends 1 file per request to `/api/process` (`3m` timeout) and reads `(json['documents'] as List).single`.

## 7. Data Flow and User Journeys

1. **Startup & Readiness:** `Workspace.initState()` calls `checkHealth()` immediately and schedules a `5s` `Timer.periodic`. While `health != 'ready'`, `HealthLabel` displays status (`checking`, `loading`, `error`, `offline`). As soon as `health == 'ready'`, `checkHealth()` triggers `processDocuments()`.
2. **Upload & Validation:** Clicking `Choose images` / `Add images` opens `FilePicker` for `png`, `jpg`, `jpeg`, `webp`. Client checks `<= 20` total docs, `<= 15 MB` per file, `<= 80 MB` cumulative batch. Accepted files enter `documents` as `UploadStatus.queued`; rejected files populate `notice`. Clicking `Try an example` loads `assets/example.png` into `documents` (verified).
3. **Sequential Extraction & Masking:** `processDocuments()` iterates through `queued` documents one by one, marking each `processing` -> calling `PhiApi.process()` -> backend decodes/EXIF-transposes/flattens -> `LocalOCR` -> `PhiDetector` -> `redact` (+ `preserve_neighbouring_ink`) -> optional `HandwritingRefiner` -> returns `DocumentResult`. Frontend sets `status = complete`, updates `selected` to the completed document, and displays `ResultView`. Failed images set `status = error` while later queued images continue; `Retry failed images` resets failed items to `queued`.
4. **Review & Manual Redaction:** User inspects `Masked image`, switches text tabs (`Detected PHI`, `Full text`, `Masked text`), expands `Check handwriting` (hidden on `Masked text`), or toggles `Add mask` to drag black rectangles via `MaskImage` -> `applyPixelMask()` re-encodes PNG bytes in memory and increments `manualMasks` without altering `extracted_text` or `masked_text`.
5. **Export:** `Download image` calls `downloadBytes()` with `document-XXX-masked.png`. When `completed > 1`, `Download all (N)` zips completed PNGs into `masked-documents.zip` using neutral filenames.

## 8. Local Development

*(Commands verified from `README.md`, `run.ps1`, `run.sh`, `backend/pyproject.toml`, and `frontend/pubspec.yaml`; runtime execution on `feature/frontend-arjun` pending Prompt 5.)*

- **Prerequisites:** Flutter `3.41+` (Dart `3.11+`), Python `3.11–3.13`, `uv`.
- **Install Frontend:** `cd frontend` -> `flutter pub get`
- **Install Backend (reference only):** `cd backend` -> `uv sync --frozen --python 3.11`
- **Environment Setup:** No `.env` file is auto-loaded. Optional frontend compile-time `--dart-define=API_BASE_URL=http://127.0.0.1:8000` for separated dev servers; leave unset for same-origin production build.
- **Run Combined App (`run.ps1` / `run.sh`):** `.\run.ps1` (or `./run.ps1 -SkipBuild`, `sh run.sh`) -> open `http://127.0.0.1:8000`.
- **Run Separately (Dev):**
  - Backend: `cd backend` -> `uv run uvicorn app.main:app --host 127.0.0.1 --port 8000 --reload --no-access-log`
  - Frontend: `cd frontend` -> `flutter run -d web-server --web-hostname 127.0.0.1 --web-port 8080 --dart-define=API_BASE_URL=http://127.0.0.1:8000`
- **Frontend Lint / Test / Build:**
  - `cd frontend` -> `flutter analyze`
  - `cd frontend` -> `flutter test`
  - `cd frontend` -> `flutter build web --release --no-web-resources-cdn`
- **Backend Tests / Lint (reference only):**
  - `cd backend` -> `uv run pytest -q`
  - `cd backend` -> `uv run ruff check app tests`

## 9. Configuration and Environment

| File / Variable | Controls | Safe Default / Example | Required |
|---|---|---|---|
| `frontend/pubspec.yaml` | App metadata, Dart SDK `^3.11.4`, dependencies, `assets/example.png` | `version: 1.0.0+1` | Yes |
| `frontend/analysis_options.yaml` | `flutter_lints` analyzer rules | `include: package:flutter_lints/flutter.yaml` | Yes |
| `API_BASE_URL` (Dart `--dart-define`) | Base URL for `PhiApi`; empty uses same-origin `Uri.base` | `""` (prod) / `"http://127.0.0.1:8000"` (dev) | Dev only |
| `OCR_MODEL_SIZE` (backend env) | PP-OCRv6 model size (`small`, `medium`, `tiny`) | `small` | No |
| `OCR_REFINE_HANDWRITING` (backend env) | Enables/disables 3-reader second pass | `1` | No |
| `OCR_MODEL_DIR` (backend env) | Local model download/cache directory | `backend/.models` | No |
| `OCR_THREADS` (backend env) | ONNX Runtime intra-op threads | `4` | No |
| `CORS_ORIGINS` (backend env) | Allowed CORS origins (comma-separated) | `http://localhost:8080,http://127.0.0.1:8080` | No |

## 10. Tests and Quality

- **Frontend (`frontend/test/`):**
  - Framework: `flutter_test` + `http/testing.dart` (`MockClient`) + fake `FilePickerPlatform`.
  - Files: `auto_processing_test.dart` (5 widget tests), `workspace_test.dart` (3 widget tests + 1 API unit test).
  - Coverage gaps: Browser `download_web.dart` Blob download path is not exercised in VM tests; `MaskImage` pointer pan/drag gestures, `ResultView` tab switching, `Download all` ZIP generation, `Clear`, and row removal (`onRemove`) do not have dedicated widget tests; no automated a11y/keyboard tests.
- **Backend (`backend/tests/` — reference only):**
  - Framework: `pytest` + `fastapi.testclient.TestClient`; linter: `ruff` (`E`, `F`, `I`, `UP`, line-length `100`).
  - Files: `test_api.py`, `test_date_policy.py`, `test_mask_edges.py`, `test_patient_roles.py`, `test_phi.py`, `test_pipeline.py`, `test_refinement.py`.
- **Evaluation scripts (`scripts/` — reference only):** `smoke_test.py`, `evaluate_handwriting.py`.

## 11. Known Issues and Technical Debt

| Issue | Evidence / location | Impact | Suggested owner / next step |
|---|---|---|---|
| `fontFamily: 'Arial'` without bundled web fonts | `frontend/lib/main.dart#L29` | Non-Windows browsers fall back to system sans-serif; metrics may differ across OSes | Frontend (evaluate bundled font or explicit fallback stack) |
| Continuous `5s` health polling even after `ready` | `frontend/lib/main.dart#L79-L82` | Polls `/api/health` every 5 seconds indefinitely while tab is open | Frontend (intentional for reconnect detection, or adjust cadence if needed) |
| Single-file request assumption in `PhiApi.process` | `frontend/lib/api.dart#L53` | Uses `.single` on `documents`; safe only while frontend sends 1 file per request | Frontend (must keep 1 file per call unless refactoring batching) |
| Client-side size check trusts `file.length()` and excludes 24 MP / animated check | `frontend/lib/main.dart#L125-L137` | 24 MP and animated WebP rejections occur server-side after upload rather than pre-flight | Frontend / Backend (server handles safely via `InvalidImage`) |
| `ResultView` manual masks have no undo or keyboard drawing | `frontend/lib/image_editor.dart`, `main.dart#L513-L537` | Manual masks overwrite `result.image` in place; only drag pointer is supported | Frontend (potential UX/accessibility improvement) |
| Missing `frontend` test coverage for `MaskImage` gestures, ZIP download, tabs, and clear/remove | `frontend/test/` | Regressions in those UI interactions are not caught by `flutter test` | Frontend (add widget tests) |
| Toolchain versions & local checks not yet run on this branch | Prompt 4 is read-only audit | Baseline `flutter analyze`, `flutter test`, `flutter build web` status on this machine is unverified | Frontend (run in Prompt 5) |

## 12. Frontend Change Map

Follow [FRONTEND_SCOPE.md](FRONTEND_SCOPE.md) before modifying any file.

- **Active React frontend targets (`frontend-react/`):**
  - `frontend-react/src/App.tsx`, `styles.css`, `components/*` (UI layout, upload queue, result review, manual masking)
  - `frontend-react/src/imageEditor.ts`, `download.ts` (canvas pixel masking and PNG/ZIP exports)
  - `frontend-react/src/api.ts`, `types.ts` (client error/timeout handling; preserve `/api/health` and `/api/process` contracts)
  - `frontend-react/src/test/*` (Vitest + Testing Library tests)
  - `frontend-react/package.json`, `vite.config.ts`, `eslint.config.js`, `tsconfig*.json`, `index.html`, `public/*`
- **Preserved Flutter baseline (`frontend/` — kept intact):**
  - `frontend/lib/*`, `frontend/test/*`, `frontend/web/*`, `frontend/pubspec.*`
- **Documentation & design governance files:**
  - `PROJECT.md`, `CHANGELOG.md`, `FRONTEND_SCOPE.md`, `AGENTS.md`, `FRONTEND_SKILLS.md`, `FRONTEND_DESIGN_SYSTEM.md`, `.agents/skills/*`, `skills-lock.json`
- **Must remain untouched (Backend / Shared / Historical):**
  - Everything in `backend/**` (`app/`, `tests/`, `pyproject.toml`, `uv.lock`, `Dockerfile`, `.dockerignore`)
  - Everything in `scripts/**` and `docs/**`
  - `frontend/assets/example.png` (used by `scripts/smoke_test.py`)
  - `run.ps1`, `run.sh`, `.gitignore`, `README.md` (unless explicitly approved)

## 13. Documentation Maintenance
- Update this file when verified architecture, file responsibilities, commands, routes, or data flow change.
- Keep descriptions concise and grounded in directly inspected source files; mark unverified items as **Needs verification**.
- Record every meaningful task in [CHANGELOG.md](CHANGELOG.md).
- Never paste secrets, credentials, `.env` contents, or private patient data here.
