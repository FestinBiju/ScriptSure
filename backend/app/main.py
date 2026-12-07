import asyncio
import logging
from contextlib import asynccontextmanager
from uuid import uuid4

from fastapi import FastAPI, HTTPException, Request
from fastapi.middleware.cors import CORSMiddleware
from starlette.concurrency import run_in_threadpool
from starlette.datastructures import UploadFile
from starlette.responses import JSONResponse
from starlette.staticfiles import StaticFiles

from .config import Settings
from .pipeline import InvalidImage, Pipeline, load_pipeline
from .schemas import BatchResponse, DocumentResult

logger = logging.getLogger("phi_mask")


class RequestLimitMiddleware:
    """Count actual bytes too, so chunked uploads cannot bypass the limit."""

    def __init__(self, app, limit: int):
        self.app, self.limit = app, limit

    async def __call__(self, scope, receive, send):
        if scope["type"] != "http":
            return await self.app(scope, receive, send)
        headers = dict(scope.get("headers", []))
        try:
            declared = int(headers.get(b"content-length", b"0"))
        except ValueError:
            declared = self.limit + 1
        if declared > self.limit:
            response = JSONResponse({"detail": "Upload exceeds the 80 MB request limit."}, 413)
            return await response(scope, receive, send)
        total = 0

        async def limited_receive():
            nonlocal total
            message = await receive()
            total += len(message.get("body", b""))
            if total > self.limit:
                raise HTTPException(413, "Upload exceeds the 80 MB request limit.")
            return message

        await self.app(scope, limited_receive, send)


def create_app(pipeline: Pipeline | None = None, settings: Settings | None = None) -> FastAPI:
    settings = settings or Settings()

    @asynccontextmanager
    async def lifespan(app):
        app.state.pipeline = pipeline
        app.state.model_error = False
        app.state.slots = asyncio.Semaphore(2 if settings.pipeline_mode == "legacy" else 1)

        async def initialize():
            try:
                app.state.pipeline = await run_in_threadpool(load_pipeline, settings)
            except Exception as exc:
                app.state.model_error = True
                logger.error("Model initialization failed (%s)", type(exc).__name__)

        task = asyncio.create_task(initialize()) if pipeline is None else None
        yield
        if task and not task.done():
            task.cancel()

    app = FastAPI(
        title="ScriptSure API",
        version="0.2.0",
        lifespan=lifespan,
        docs_url="/docs" if settings.pipeline_mode == "legacy" else None,
        redoc_url="/redoc" if settings.pipeline_mode == "legacy" else None,
    )
    app.add_middleware(RequestLimitMiddleware, limit=settings.max_request_bytes)
    app.add_middleware(
        CORSMiddleware,
        allow_origins=list(settings.cors_origins),
        allow_methods=["GET", "POST"],
        allow_headers=["Content-Type"],
    )

    @app.middleware("http")
    async def privacy_headers(request, call_next):
        response = await call_next(request)
        response.headers["Cache-Control"] = "no-store"
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["Referrer-Policy"] = "no-referrer"
        if settings.pipeline_mode != "legacy":
            response.headers["Content-Security-Policy"] = (
                "default-src 'self'; connect-src 'self'; "
                "script-src 'self' 'wasm-unsafe-eval'; style-src 'self' 'unsafe-inline'; "
                "img-src 'self' data: blob:; font-src 'self' data:; worker-src 'self' blob:; "
                "object-src 'none'; base-uri 'self'; frame-ancestors 'none'"
            )
        return response

    @app.get("/api/health")
    async def health():
        ready = app.state.pipeline is not None
        failed = app.state.model_error
        runtime = {}
        if ready and settings.pipeline_mode != "legacy":
            try:
                runtime = await run_in_threadpool(app.state.pipeline.readiness)
            except Exception:
                ready, failed = False, True
        return JSONResponse(
            {
                "status": "ready" if ready else "error" if failed else "loading",
                "model": app.state.pipeline.name
                if ready
                else (
                    f"PP-OCRv6 {settings.model_size}"
                    if settings.pipeline_mode == "legacy"
                    else "Local VLM unavailable"
                ),
                "pipeline_mode": settings.pipeline_mode,
                "runtime": runtime,
                "language": "English",
                "max_files": settings.max_files,
                "max_file_bytes": settings.max_file_bytes,
            },
            status_code=503 if failed else 200,
        )

    @app.post("/api/process", response_model=BatchResponse)
    async def process(request: Request):
        if app.state.pipeline is None:
            raise HTTPException(
                503, "The selected model is not ready. Wait for loading or check backend logs."
            )
        if app.state.slots.locked():
            raise HTTPException(429, "The backend is busy. Please retry shortly.")
        if not request.headers.get("content-type", "").startswith("multipart/form-data"):
            raise HTTPException(415, "Send images as multipart/form-data using the files field.")
        async with app.state.slots:
            # The form context closes all temporary upload files, including on errors.
            async with request.form(max_files=settings.max_files, max_fields=0) as form:
                uploads = form.getlist("files")
                if not uploads or any(not isinstance(item, UploadFile) for item in uploads):
                    raise HTTPException(422, "Provide at least one image in the files field.")
                if any(key != "files" for key in form):
                    raise HTTPException(422, "Only the files field is supported.")
                results = []
                for upload in uploads:
                    # Filename is display-only; it is never used as a filesystem path.
                    filename = (
                        (upload.filename or "document").replace("\\", "/").split("/")[-1][:200]
                    )
                    data = await upload.read(settings.max_file_bytes + 1)
                    try:
                        result = await run_in_threadpool(app.state.pipeline.process, data, filename)
                    except InvalidImage as exc:
                        result = DocumentResult(
                            id=uuid4().hex, filename=filename, status="error", error=str(exc)
                        )
                    except Exception as exc:
                        # Do not log document data, text, or filenames.
                        logger.error("Document processing failed (%s)", type(exc).__name__)
                        result = DocumentResult(
                            id=uuid4().hex,
                            filename=filename,
                            status="error",
                            error="This image could not be processed safely. "
                            "Try a clearer image or retry.",
                        )
                    results.append(result)
                return BatchResponse(documents=results, model=app.state.pipeline.name)

    if settings.web_dir.is_dir():
        app.mount("/", StaticFiles(directory=settings.web_dir, html=True), name="frontend")
    return app


app = create_app()
