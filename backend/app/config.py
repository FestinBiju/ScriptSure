import os
from dataclasses import dataclass, field
from pathlib import Path


@dataclass(frozen=True)
class Settings:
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
