from dataclasses import dataclass, field
from typing import Literal

from pydantic import BaseModel

PhiKind = Literal["NAME", "GEOGRAPHIC", "DATE", "PHONE", "SSN", "IDENTIFIER"]
Polygon = list[list[float]]


@dataclass
class Word:
    text: str
    start: int
    end: int
    polygon: Polygon
    confidence: float | None = None


@dataclass
class Line:
    text: str
    confidence: float
    polygon: Polygon
    words: list[Word] = field(default_factory=list)
    start: int = 0
    end: int = 0


class Entity(BaseModel):
    kind: PhiKind
    text: str
    start: int
    end: int
    source: str


class Region(BaseModel):
    kind: PhiKind
    box: list[int]
    scope: Literal["word", "line", "field"]
    source: str = "ocr"


class HandwritingReview(BaseModel):
    kind: Literal["NAME", "DATE", "GEOGRAPHIC", "PHONE", "SSN", "IDENTIFIER", "TEXT"]
    original: str
    reading: str
    alternatives: list[str] = []
    applied: bool = False
    reason: str


class DocumentResult(BaseModel):
    id: str
    filename: str
    status: Literal["completed", "needs_review", "error"]
    error: str | None = None
    extracted_text: str = ""
    raw_extracted_text: str = ""
    handwriting_reviews: list[HandwritingReview] = []
    masked_text: str = ""
    entities: list[Entity] = []
    regions: list[Region] = []
    masked_image_base64: str | None = None
    width: int = 0
    height: int = 0
    processing_ms: int = 0
    low_confidence_lines: int = 0
    unreadable_regions: int = 0
    layout_mask_count: int = 0
    warnings: list[str] = []


class BatchResponse(BaseModel):
    documents: list[DocumentResult]
    model: str
