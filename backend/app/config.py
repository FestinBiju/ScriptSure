import os
from dataclasses import dataclass, field
from pathlib import Path


@dataclass(frozen=True)
class Settings:
    pipeline_mode: str = field(default_factory=lambda: os.getenv("PHI_PIPELINE", "legacy"))
    vlm_url: str = field(default_factory=lambda: os.getenv("VLM_URL", "http://127.0.0.1:11435"))
    vlm_lock: Path = field(
        default_factory=lambda: Path(
            os.getenv(
                "VLM_MODEL_LOCK",
                str(Path(__file__).resolve().parents[2] / ".runtime/vlm-phi/model-lock.json"),
            )
        )
    )
    vlm_max_seconds: float = 240.0
    vlm_request_seconds: float = 90.0
    vlm_max_calls: int = 24
    vlm_max_views: int = 9
    vlm_max_candidates: int = 48
    vlm_max_verifications: int = 12
    vlm_max_local_ocr: int = 4
    vlm_max_audit_repairs: int = 2
    vlm_overview_side: int = 1280
    vlm_tile_side: int = 896
    vlm_tile_overlap: int = 128
    vlm_detail_trigger: int = 1200
    vlm_max_work_pixels: int = 16_000_000
    vlm_context: int = 8192
    vlm_output_tokens: int = 3072
    vlm_audit: bool = True
    vlm_context_reading: bool = True
    max_files: int = 20
    max_file_bytes: int = 15 * 1024 * 1024
    max_request_bytes: int = 80 * 1024 * 1024
    max_pixels: int = 24_000_000
    review_confidence: float = 0.80
    refine_handwriting: bool = field(
        default_factory=lambda: (
            os.getenv("OCR_REFINE_HANDWRITING", "1").lower() not in {"0", "false", "no"}
        )
    )
    max_refinement_fields: int = 8
    model_size: str = field(default_factory=lambda: os.getenv("OCR_MODEL_SIZE", "small"))
    model_dir: Path = field(
        default_factory=lambda: Path(
            os.getenv("OCR_MODEL_DIR", str(Path(__file__).resolve().parents[1] / ".models"))
        )
    )
    threads: int = field(default_factory=lambda: int(os.getenv("OCR_THREADS", "4")))
    cors_origins: tuple[str, ...] = field(
        default_factory=lambda: tuple(
            os.getenv("CORS_ORIGINS", "http://localhost:8080,http://127.0.0.1:8080").split(",")
        )
    )
    web_dir: Path = field(
        default_factory=lambda: Path(__file__).resolve().parents[2] / "frontend" / "build" / "web"
    )

    def __post_init__(self):
        if self.pipeline_mode not in {"legacy", "vlm-direct", "vlm-grounded"}:
            raise ValueError("PHI_PIPELINE must be legacy, vlm-direct or vlm-grounded")
        if not 0 <= self.vlm_tile_overlap < self.vlm_tile_side or self.vlm_tile_side < 64:
            raise ValueError("Invalid VLM tile geometry")
        if (
            min(
                self.vlm_max_calls,
                self.vlm_max_views,
                self.vlm_max_candidates,
                self.vlm_overview_side,
                self.vlm_max_work_pixels,
                self.vlm_output_tokens,
            )
            < 1
        ):
            raise ValueError("VLM work budgets must be positive")
        if min(self.vlm_max_verifications, self.vlm_max_local_ocr, self.vlm_max_audit_repairs) < 0:
            raise ValueError("VLM retry budgets cannot be negative")
        if min(self.vlm_max_seconds, self.vlm_request_seconds) <= 0:
            raise ValueError("VLM time limits must be positive")
