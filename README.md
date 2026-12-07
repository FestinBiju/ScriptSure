# ScriptSure

A minimal Flutter web app with a local FastAPI REST backend. Upload one image or a batch to automatically extract and mask patient information, then review the masks and download PNG images or a ZIP.

**English documents.** Accepts PNG, JPEG and still WebP images, including printed, handwritten and mixed content. Up to 20 images, 15 MB each, 24 megapixels per image, and 80 MB per batch. PDFs and multipage/animated images are not supported.

## Run locally

Prerequisites: Flutter 3.41+ with Dart 3.11+, Python 3.11–3.13, and [uv](https://docs.astral.sh/uv/getting-started/installation/).

From this folder in PowerShell:

```powershell
.\run.ps1
```

Then open **http://127.0.0.1:8000**. The same server serves the built Flutter app and API. First startup downloads OCR weights; the interface shows model-loading status. Later starts use the cached models. No API key is needed.

If the Flutter build is already current: `./run.ps1 -SkipBuild`. On macOS/Linux: `sh run.sh`.

Select **Try an example** to use a bundled fictional document. The example uses printed text and a script font; it is not a real handwriting benchmark.

## Development

Run these in separate terminals:

```powershell
cd backend
uv sync --frozen --python 3.11
uv run uvicorn app.main:app --host 127.0.0.1 --port 8000 --reload --no-access-log
```

```powershell
cd frontend
flutter pub get
flutter run -d web-server --web-hostname 127.0.0.1 --web-port 8080 --dart-define=API_BASE_URL=http://127.0.0.1:8000
```

Open http://127.0.0.1:8080. CORS allows only localhost/127.0.0.1 on port 8080 by default. `API_BASE_URL` is a Flutter compile-time setting; leave it unset for the same-origin production build.

## How it works

1. The backend validates image bytes and dimensions, applies EXIF orientation, and flattens transparency onto white.
2. **PP-OCRv6 small**, through RapidOCR and ONNX Runtime, detects all text regions and supplies an initial printed-text reading and word coordinates. Detection runs separately from recognition, so an unreadable value keeps its image coordinates instead of disappearing from the pipeline.
3. A local **spaCy English NER model**, contextual field rules, date patterns and phone-number parsing find the requested categories:
   - Patient, relative and employer names, including repeated mentions.
   - Street addresses, cities, counties and postal codes. Known US/Indian state names and country-only fields are retained. Ambiguous locations are handled conservatively.
   - Dates, including DOB, admission, discharge and appointment dates, are deliberately **kept visible** under this project's selected masking policy. Date recognition still helps avoid mistaking them for phone numbers or names.
   - Phone numbers, including common international forms.
   - SSNs and labelled patient identifiers such as MRN, UHID, patient ID, insurance/member IDs, Aadhaar and passport numbers.
   Explicit clinician fields, doctor titles and adjacent clinic contact blocks are excluded. Patient-field context takes precedence, including when the patient is a doctor. Printed name labels can identify nearby handwritten name boxes even when NER misses the spelling. Height, weight, blood pressure, doses and durations are retained.
4. A **form-layout pass** associates printed patient labels such as Name, Address, Phone, SSN and MRN with values to their right or directly below. It stops at other labels, clinical headings, provider blocks and column gaps. Detected unreadable values get opaque field masks. A label with no detected value gets a bounded possible-value band on the same row. These masks do not require a successful transcription. This is a geometric rules engine; PP-OCR itself does not classify PHI.
5. **TrOCR** (`microsoft/trocr-base-handwritten`) reads rectified single-line crops of likely handwriting: uncertain patient values and other low-confidence lines, including clinical handwriting. Confident printed labels remain with PP-OCRv6. Accepted readings are incorporated before a second PHI analysis; disagreements remain visible for review. Model scores are not treated as directly comparable. Generated text never supplies image coordinates. Routing is heuristic, not a trained handwriting classifier; `TROCR_ROUTE=all` also checks other non-label lines.
6. Masks from the initial reading, layout and revised reading are combined. A new reading can add a mask but cannot remove an existing one. Matching word regions are painted opaque black with padding constrained near adjacent words; unaligned spans use the detected line. TrOCR crops retain their detector coordinates as a single unit, without invented word positions. Invalid coordinates fail the document. The API returns the original and revised text, typed PHI spans, handwriting reviews, warnings and a flattened PNG. Batch processing and manual masks work as before.

The **Add mask** control lets you draw additional black rectangles. They are flattened into exported image pixels, including ZIP downloads. Manual image masks do not modify the extracted text. Download filenames are neutral (`document-001-masked.png`) to avoid copying PHI from input filenames.

### Model choice

The default split uses PP-OCRv6 small for detection and the first reading, plus TrOCR base handwritten for selected handwriting crops. Set `OCR_MODEL_SIZE=medium` for larger PP-OCR detection/recognition models, or `tiny` for speed. Both readers run locally; no API key or inference service is needed. PyTorch CPU wheels are selected on Windows and Linux; macOS uses the standard PyTorch wheel.

TrOCR is enabled by default and initialized before the API reports readiness. The base checkpoint adds roughly 300 million parameters, a substantial first download, memory and CPU latency. Up to 32 crops are checked per document, with patient fields prioritized; hitting the limit produces a warning. Set `OCR_REFINE_HANDWRITING=0` to disable TrOCR while retaining layout masking. `TROCR_MODEL` may point to a compatible Hugging Face checkpoint or local model directory; alternative tokenizers may require additional packages (for example, `sentencepiece` for TrOCR small). Use `TROCR_REVISION` to pin a checkpoint revision. Downloads are cached under `OCR_MODEL_DIR/trocr`.

TrOCR was trained on English handwriting, not specifically on medical abbreviations or doctors' prescriptions. A confident generated reading can still be wrong. Readings below the acceptance threshold, truncated generations, confident PP-OCR disagreements, changes to recognized dates and generated field labels are kept as review suggestions. The split is an architectural improvement to evaluate, not a claim of higher transcription accuracy. See the [split architecture and validation](docs/split-ocr.md). The older [ensemble evaluation](docs/handwriting-refinement-2026-10-23.md) describes the previous version.

Sources: [PaddleOCR PP-OCRv6](https://github.com/PaddlePaddle/PaddleOCR/blob/main/docs/version3.x/algorithm/PP-OCRv6/PP-OCRv6.en.md), [RapidOCR](https://github.com/RapidAI/RapidOCR), [TrOCR model card](https://huggingface.co/microsoft/trocr-base-handwritten), [Transformers TrOCR](https://huggingface.co/docs/transformers/en/model_doc/trocr).

| Backend environment variable | Default |
| --- | --- |
| `OCR_MODEL_SIZE` | `small` (`small`, `medium`, `tiny`) |
| `OCR_REFINE_HANDWRITING` | `1` (`0`, `false`, or `no` disables TrOCR) |
| `TROCR_MODEL` | `microsoft/trocr-base-handwritten` |
| `TROCR_REVISION` | `main` (set a commit SHA for reproducibility) |
| `TROCR_DEVICE` | `cpu` (use `cuda` only with a CUDA-enabled PyTorch installation) |
| `TROCR_ROUTE` | `uncertain` (`all` checks all eligible non-label lines) |
| `TROCR_MAX_LINES` | `32` |
| `OCR_MODEL_DIR` | `backend/.models` |
| `OCR_THREADS` | `4` |
| `CORS_ORIGINS` | `http://localhost:8080,http://127.0.0.1:8080` |

PowerShell example: `$env:OCR_MODEL_SIZE = 'medium'`, then restart the server. Environment variables are read at startup; `.env` files are not loaded automatically.

## Experimental PHI beta 2

The `codex/phi-beta-2` branch adds an opt-in page recovery path. Set
`OCR_PIPELINE=beta` before starting the backend; the default remains `legacy`.
The beta adds overlapping PPOCR tiles, source-coordinate transforms, local detection
retries, separation of distinct ink lines, fragment joining, supported field
continuations, and additional TrOCR crop checks. Ambiguous regions are linked to
highlights in the image review UI. Those highlights do not change exported pixels.

This is an initial implementation, not completion of the architecture or an accuracy
guarantee. Curved/touching lines, mirrored show-through, unknown roles, and precise
masking within mixed clinical/PHI lines remain difficult. See the
[build plan](docs/phi-beta-2-plan.md) and
[measured checkpoint results](docs/phi-beta-2-checkpoint-2026-12-07.md).

For the cached TrOCR small checkpoint used in the local comparisons, launch from
`backend/` with its optional tokenizer dependency preserved:

```powershell
uv sync --frozen --python 3.11 --extra trocr-small
$env:OCR_PIPELINE = 'beta'
$env:TROCR_MODEL = (Resolve-Path .models/trocr-small-handwritten).Path
uv run --no-sync uvicorn app.main:app --host 127.0.0.1 --port 8000
```

This example requires the checkpoint to exist locally. Other checkpoints can use
their existing `TROCR_MODEL` setting. Set `OCR_PIPELINE=legacy` to return to the
original path. The standard launch script synchronizes only default dependencies;
use the command above when selecting the optional small tokenizer.

Beta responses add `review_regions` (source-image boxes, stage, and review reason)
and `coverage` (tile/retry counts and unresolved/budget status). Legacy responses
return an empty region list and null coverage. `handwriting_reviews` can also include
`region_id` and `box`. Existing image, text, entities, and masking fields remain.

Detection budgets are configured on `Settings`: 1,280-pixel tiles with 192-pixel
overlap, at most 32 tiles, 512 detection regions, 50 million additional detection
pixels, and eight local retries. The 45-second detection budget is checked between
calls; it is not a hard deadline for the complete pipeline or an in-flight model
call. Additional TrOCR crop variants are capped at 16, alongside `TROCR_MAX_LINES`.

## REST API

Interactive API documentation: http://127.0.0.1:8000/docs

- `GET /api/health` → `ready`, `loading`, or `error`, model name and upload limits.
- `POST /api/process` → multipart form with one or more `files` fields.

```powershell
curl.exe -X POST http://127.0.0.1:8000/api/process -F "files=@scan-1.png" -F "files=@scan-2.jpg"
```

Successful response shape:

```json
{
  "model": "PP-OCRv6 small / ONNX CPU + TrOCR (microsoft/trocr-base-handwritten) + field layout",
  "documents": [{
    "id": "…",
    "filename": "scan-1.png",
    "status": "needs_review",
    "extracted_text": "Patient name: Alex Morgan",
    "raw_extracted_text": "Patient name: Alex Morgan",
    "handwriting_reviews": [],
    "masked_text": "Patient name: [NAME]",
    "entities": [{"kind": "NAME", "text": "Alex Morgan", "start": 14, "end": 25, "source": "field"}],
    "regions": [{"kind": "NAME", "box": [100, 20, 250, 60], "scope": "word", "source": "ocr"}],
    "masked_image_base64": "…",
    "width": 1400,
    "height": 1550,
    "processing_ms": 1000,
    "low_confidence_lines": 0,
    "unreadable_regions": 0,
    "layout_mask_count": 0,
    "warnings": ["Review automatic masks before sharing. OCR can miss handwriting even when its confidence is high."]
  }]
}
```

The numeric values above are illustrative, not a speed claim. Automatic outputs return `needs_review`: high OCR confidence does not establish complete masking. Additional warnings identify low-confidence text, no detected text/PHI, or conservative line masking. `error` includes a message and no output image. A mixed batch returns HTTP 200 with each document's status. Request-level limits use 400/413, unsupported request types 415, missing fields 422, busy backend 429, and unavailable models 503. Text spans use Python Unicode character offsets into `extracted_text`; image boxes use oriented-image pixels. Region boxes bound each mask; the PNG is authoritative because a box can contain a small notch preserving neighbouring clinical ink. Returned masked entity kinds are `NAME`, `GEOGRAPHIC`, `PHONE`, `SSN` and `IDENTIFIER`. `DATE` remains an internal recognition category and is never returned as a mask under the selected policy.

`raw_extracted_text` preserves the PP-OCRv6 pass. `extracted_text` incorporates accepted TrOCR readings. Each `handwriting_reviews` entry contains `kind` (a PHI kind or `TEXT` for general handwriting), `original`, `reading`, `alternatives`, `applied`, and a human-readable `reason`. An applied reading still needs checking. **Check handwriting** shows these details only beside the extracted information. Downloading the masked image does not embed these text fields.

`regions[].scope` is `word`, `line`, or `field`. A `field` mask may have no corresponding text entity because its value was unreadable or not detected. Its `source` is `layout-field` or `layout-inferred`; normal OCR masks use `ocr`. `unreadable_regions` counts empty first-pass recognitions, even if TrOCR later recovers them. `layout_mask_count` counts additional opaque field masks, not all PHI spans found by layout. Image-only inferred masks do not invent extracted values or character offsets.

## Verification

```powershell
cd backend
uv sync --frozen
uv run pytest -q
uv run ruff check app tests
uv run python ../scripts/smoke_test.py
cd ../frontend
flutter analyze
flutter test
flutter build web --release --no-web-resources-cdn
```

The smoke test runs the real OCR weights twice, verifies name/address/phone masking on the fictional fixture, checks that dates, clinical instructions and state text remain, and saves a masked example and measured timings under ignored `.runtime/`.

The [split validation notes](docs/split-ocr.md) describe this branch. The earlier evaluation documents record historical results and are not measurements of the new split. From the repository root, run `backend/.venv/Scripts/python.exe scripts/evaluate_handwriting.py`, optionally with `--api http://127.0.0.1:8000` to check the running REST service. Public inputs are downloaded into ignored `.runtime/evaluation/`; source hashes and independently selected regions are in `scripts/evaluation_cases.json`. The small regression set is not a general handwriting-accuracy benchmark.

## Data handling and limits

OCR and PHI detection execute locally after model downloads. No document database, cloud inference, analytics, or application-level document storage is used. Browser state is in memory until cleared/refreshed. The multipart parser may temporarily spool large uploads to the operating system's temp folder; its files are closed/deleted after each request. Use appropriate temp storage on the deployment host. Responses use `Cache-Control: no-store`, and server errors omit document text and filenames.

This is a local MVP, with no authentication. Keep the default loopback binding for local use. A shared deployment needs authentication, HTTPS, access controls and operational policies. The selected masking policy is not a full de-identification standard: dates are intentionally retained, and identifiers such as email addresses, faces and fingerprints are outside scope. Patient dates can still be identifying information; [HIPAA Safe Harbor generally requires removing individual-related date elements other than the year](https://www.hhs.gov/hipaa/for-professionals/special-topics/de-identification/index.html). OCR and context detection can miss PHI or confuse patient/provider roles, particularly with cursive handwriting, faint text and unfamiliar layouts. Review the image and add masks before sharing; the app does not certify that a document is de-identified.

An optional backend-only Dockerfile is included. Build with `docker build -t phi-mask-api backend`; it preloads the configured default models. Serve a separately built Flutter frontend or place the services behind the same origin. The Docker workflow requires Docker and network access during image build.
