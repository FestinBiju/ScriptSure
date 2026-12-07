# ScriptSure

> **VLM-phi research branch.** Local Qwen3-VL interprets document images and patient
> roles, then validated geometry produces opaque masks on the original pixels.
> Direct vision and optional PPOCR geometry modes are separate from the earlier beta.
> Start with [local VLM setup](docs/vlm-local-setup.md), [AGENTS.md](AGENTS.md),
> [skills.md](skills.md), and the [build/evaluation plan](docs/vlm-phi-plan.md).
> **The measured accuracy gate failed:** both VLM modes missed more annotated PHI
> than the original baseline. Results require full-page review. See the
> [comparison report](docs/vlm-validation-2026-12-07.md); independent accuracy and
> OS-egress validation remain open.

After provisioning, run `backend/.venv/Scripts/python.exe scripts/run_vlm.py --mode vlm-direct`
from the root and open **http://127.0.0.1:8001**. `vlm-grounded` compares
optional cached OCR boundaries. Review highlights explain uncertain areas, and
Add mask / Restore area provide local pixel corrections. Dates remain visible under
the selected policy. Readings represent detected fields, not full transcriptions.

The following original documentation describes the **legacy OCR comparator** and
its port-8000 launchers. Its historical measurements are not VLM measurements.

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
2. **PaddleOCR PP-OCRv6 small**, run through RapidOCR and ONNX Runtime on CPU, returns text and word coordinates. One cached engine is reused across requests. Inference is serialized to avoid CPU oversubscription.
3. A local **spaCy English NER model**, contextual field rules, date patterns and phone-number parsing find the requested categories:
   - Patient, relative and employer names, including repeated mentions.
   - Street addresses, cities, counties and postal codes. Known US/Indian state names and country-only fields are retained. Ambiguous locations are handled conservatively.
   - Dates, including DOB, admission, discharge and appointment dates, are deliberately **kept visible** under this project's selected masking policy. Date recognition still helps avoid mistaking them for phone numbers or names.
   - Phone numbers, including common international forms.
   - SSNs and labelled patient identifiers such as MRN, UHID, patient ID, insurance/member IDs, Aadhaar and passport numbers.
   Explicit clinician fields, doctor titles and adjacent clinic contact blocks are excluded. Patient-field context takes precedence, including when the patient is a doctor. Printed name labels can identify nearby handwritten name boxes even when NER misses the spelling. Height, weight, blood pressure, doses and durations are retained.
4. Matching word regions are painted opaque black with padding for handwriting strokes, constrained near adjacent words. When a neighbouring clinical line overlaps the padding, separate ink components anchored to that line can be preserved; sensitive or ambiguous connected strokes stay masked. Overlapping masks are combined so one mask cannot undo another. If word alignment is incomplete, the whole detected line is masked. Invalid coordinates fail the document instead of returning a misleading success.
5. A recognition-only second pass re-reads uncertain name crops and suspect numeric date fields with three local recognizers and contrast/padding variants. It applies a reading only when at least two distinct models agree and confidence checks pass. Date separator repairs must have one valid interpretation; a readable original year is preserved. These text edits never change the already-rendered mask coordinates. The original transcription and alternative readings remain available for review.
6. The API returns extracted text, typed PHI spans, masked text, handwriting review suggestions, confidence warnings and a flattened PNG without source metadata. The UI processes batch images one by one for per-image progress and partial failures. The API also accepts multiple files in a single call.

The **Add mask** control lets you draw additional black rectangles. They are flattened into exported image pixels, including ZIP downloads. Manual image masks do not modify the extracted text. Download filenames are neutral (`document-001-masked.png`) to avoid copying PHI from input filenames.

### Model choice

There is no universally best model for every handwriting style. PP-OCRv6 small is the default CPU speed/accuracy compromise. The upstream benchmarks include printed and handwritten English; evaluate it on representative documents before relying on it. Set `OCR_MODEL_SIZE=medium` for a larger model with stronger published recognition results at higher CPU cost, or `tiny` for speed with lower handwriting accuracy.

Handwriting refinement is enabled by default. It combines the base recognizer with PP-OCRv6 medium (small when the base is medium) and PP-OCRv5 English mobile on at most eight selected fields per document. The two additional recognizers are cached and initialized before the API reports readiness. This adds model memory and processing time: the supplied certificate took 4.2 seconds in the recorded API check after initialization. Set `OCR_REFINE_HANDWRITING=0` to use only the base OCR. Crop variants are used for recognition only; neither the uploaded image nor its clinical text is altered by preprocessing.

Agreement does not establish the correct spelling of an unfamiliar name. The supplied first name still has two character errors, down from four, and remains flagged for review. Separator reconstruction currently handles numeric dates with a four-digit year; unsupported or ambiguous formats retain the original transcription. See the [handwriting refinement evaluation](docs/handwriting-refinement-2026-10-23.md) for measured results and limits.

Sources: [PaddleOCR PP-OCRv6 model benchmarks](https://github.com/PaddlePaddle/PaddleOCR/blob/main/docs/version3.x/algorithm/PP-OCRv6/PP-OCRv6.en.md), [RapidOCR model selection](https://rapidai.github.io/RapidOCRDocs/main/en/model_list/), [RapidOCR output and word boxes](https://rapidai.github.io/RapidOCRDocs/main/en/install_usage/rapidocr/usage/).

| Backend environment variable | Default |
| --- | --- |
| `OCR_MODEL_SIZE` | `small` (`small`, `medium`, `tiny`) |
| `OCR_REFINE_HANDWRITING` | `1` (`0`, `false`, or `no` disables the extra readers) |
| `OCR_MODEL_DIR` | `backend/.models` |
| `OCR_THREADS` | `4` |
| `CORS_ORIGINS` | `http://localhost:8080,http://127.0.0.1:8080` |

PowerShell example: `$env:OCR_MODEL_SIZE = 'medium'`, then restart the server. Environment variables are read at startup; `.env` files are not loaded automatically.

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
  "model": "PP-OCRv6 small / ONNX CPU + name/date crop ensemble",
  "documents": [{
    "id": "…",
    "filename": "scan-1.png",
    "status": "needs_review",
    "extracted_text": "Patient name: Alex Morgan",
    "raw_extracted_text": "Patient name: Alex Morgan",
    "handwriting_reviews": [],
    "masked_text": "Patient name: [NAME]",
    "entities": [{"kind": "NAME", "text": "Alex Morgan", "start": 14, "end": 25, "source": "field"}],
    "regions": [{"kind": "NAME", "box": [100, 20, 250, 60], "scope": "word"}],
    "masked_image_base64": "…",
    "width": 1400,
    "height": 1550,
    "processing_ms": 1000,
    "low_confidence_lines": 0,
    "warnings": ["Review automatic masks before sharing. OCR can miss handwriting even when its confidence is high."]
  }]
}
```

The numeric values above are illustrative, not a speed claim. Automatic outputs return `needs_review`: high OCR confidence does not establish complete masking. Additional warnings identify low-confidence text, no detected text/PHI, or conservative line masking. `error` includes a message and no output image. A mixed batch returns HTTP 200 with each document's status. Request-level limits use 400/413, unsupported request types 415, missing fields 422, busy backend 429, and unavailable models 503. Text spans use Python Unicode character offsets into `extracted_text`; image boxes use oriented-image pixels. Region boxes bound each mask; the PNG is authoritative because a box can contain a small notch preserving neighbouring clinical ink. Returned masked entity kinds are `NAME`, `GEOGRAPHIC`, `PHONE`, `SSN` and `IDENTIFIER`. `DATE` remains an internal recognition category and is never returned as a mask under the selected policy.

`raw_extracted_text` preserves the first OCR pass. `extracted_text` incorporates accepted crop readings. Each `handwriting_reviews` entry contains `kind` (`NAME` or `DATE`), `original`, `reading`, `alternatives`, `applied`, and a human-readable `reason`. An applied reading is still a suggestion to check, not a verified transcription. In the UI, **Check handwriting** shows these details beside the extracted information; it is hidden in the **Masked text** view because name suggestions contain unmasked information. Downloading the masked image does not embed these text fields.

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

The [handwriting refinement evaluation](docs/handwriting-refinement-2026-10-23.md) records the current behavior: improved crop recognition, dates retained, 40 masked regions and 61 preserved regions passing on 12 readable images, with one unreadable image still flagged. The [initial evaluation](docs/evaluation-2026-10-23.md) and [patient/provider correction](docs/patient-provider-fix-2026-10-23.md) record historical results before the date policy changed. From the repository root, run `backend/.venv/Scripts/python.exe scripts/evaluate_handwriting.py`, optionally with `--api http://127.0.0.1:8000` to check the running REST service. Public inputs are downloaded into ignored `.runtime/evaluation/`; source hashes and independently selected regions are in `scripts/evaluation_cases.json`. The small passing regression set is not a general handwriting-accuracy claim.

## Data handling and limits

OCR and PHI detection execute locally after model downloads. No document database, cloud inference, analytics, or application-level document storage is used. Browser state is in memory until cleared/refreshed. The multipart parser may temporarily spool large uploads to the operating system's temp folder; its files are closed/deleted after each request. Use appropriate temp storage on the deployment host. Responses use `Cache-Control: no-store`, and server errors omit document text and filenames.

This is a local MVP, with no authentication. Keep the default loopback binding for local use. A shared deployment needs authentication, HTTPS, access controls and operational policies. The selected masking policy is not a full de-identification standard: dates are intentionally retained, and identifiers such as email addresses, faces and fingerprints are outside scope. Patient dates can still be identifying information; [HIPAA Safe Harbor generally requires removing individual-related date elements other than the year](https://www.hhs.gov/hipaa/for-professionals/special-topics/de-identification/index.html). OCR and context detection can miss PHI or confuse patient/provider roles, particularly with cursive handwriting, faint text and unfamiliar layouts. Review the image and add masks before sharing; the app does not certify that a document is de-identified.

An optional backend-only Dockerfile is included. Build with `docker build -t phi-mask-api backend`; it preloads the configured default models. Serve a separately built Flutter frontend or place the services behind the same origin. The Docker workflow requires Docker and network access during image build.
