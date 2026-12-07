"""Small bounded model schemas; no generated code or executable tools."""

import math
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator

Kind = Literal["NAME", "GEOGRAPHIC", "PHONE", "SSN", "IDENTIFIER", "DATE", "CLINICAL", "OTHER"]
Role = Literal["patient", "relative", "employer", "provider", "clinical", "unknown"]
Evidence = Literal[
    "patient_label",
    "relative_label",
    "employer_label",
    "patient_narrative",
    "provider_label",
    "clinical_context",
    "unclear",
]


class BoxRecord(BaseModel):
    model_config = ConfigDict(extra="forbid")
    box: tuple[float, float, float, float]

    @model_validator(mode="after")
    def validate_box(self):
        x0, y0, x1, y1 = self.box
        if not all(math.isfinite(v) and 0 <= v <= 1000 for v in self.box):
            raise ValueError("Coordinates must be finite and normalized to 0..1000")
        if x1 <= x0 or y1 <= y0:
            raise ValueError("Box must have positive area")
        return self


class Candidate(BaseModel):
    model_config = ConfigDict(extra="forbid")
    text: str = Field(max_length=240)
    kind: Kind
    role: Role
    action: Literal["mask", "preserve", "review"]
    evidence: Evidence
    box: tuple[float, float, float, float]

    @model_validator(mode="after")
    def validate_box(self):
        return BoxRecord.validate_box(self)


class Scan(BaseModel):
    model_config = ConfigDict(extra="forbid")
    complete: bool
    regions: list[Candidate] = Field(max_length=48)


class PageReading(BaseModel):
    model_config = ConfigDict(extra="forbid")
    text: str = Field(max_length=8000)
    complete: bool


class Verification(BoxRecord):
    text: str = Field(max_length=240)
    boundary: Literal["value_only", "mixed", "unclear"]


class Audit(BaseModel):
    model_config = ConfigDict(extra="forbid")
    complete: bool
    remaining: list[Candidate] = Field(max_length=16)
    overmasked: list[BoxRecord] = Field(max_length=16)


POLICY_ID = "patient-fields-preserve-dates-v1"


def policy_action(candidate):
    """The selected application policy overrides contradictory model suggestions."""
    if candidate.kind in {"DATE", "CLINICAL", "OTHER"}:
        return "preserve"
    if candidate.role in {"provider", "clinical"}:
        consistent = candidate.evidence in {"provider_label", "clinical_context"}
        return "preserve" if candidate.action == "preserve" and consistent else "review"
    evidence = {
        "patient": {"patient_label", "patient_narrative"},
        "relative": {"relative_label", "patient_narrative"},
        "employer": {"employer_label", "patient_narrative"},
    }
    if candidate.evidence not in evidence.get(candidate.role, set()):
        return "review"
    if candidate.action == "review":
        return "review"
    # Category + occurrence role + explicit evidence determine this policy. A model
    # cannot exempt a supported patient identifier merely by proposing 'preserve'.
    return "mask"
