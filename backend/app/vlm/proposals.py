"""Occurrence-specific candidates, including disagreement and explicit dispositions."""

from dataclasses import dataclass, field

from ..geometry import polygon_iou, validated_polygon
from .contracts import Candidate, policy_action


@dataclass
class Proposal:
    id: str
    candidate: Candidate
    polygon: list[list[float]]
    views: list[str] = field(default_factory=list)
    state: str = "proposed"
    reason: str = ""
    localization: str = "unresolved"
    polygons: list[list[list[float]]] = field(default_factory=list)
    conflict: bool = False


def normalized_text(value):
    return " ".join(value.casefold().split())


def add_proposals(existing, scan, view, maximum):
    problems = set()
    for candidate in scan.regions:
        polygon = view.map_box(candidate.box)
        try:
            validated_polygon(polygon)
        except ValueError:
            problems.add("geometry")
            continue
        duplicate = next((p for p in existing if polygon_iou(p.polygon, polygon) >= 0.6), None)
        if duplicate:
            duplicate.views.append(view.id)
            old = duplicate.candidate
            if (
                old.kind != candidate.kind
                or old.role != candidate.role
                or policy_action(old) != policy_action(candidate)
                or (
                    old.text
                    and candidate.text
                    and normalized_text(old.text) != normalized_text(candidate.text)
                )
            ):
                duplicate.conflict = True
            continue
        if len(existing) >= maximum:
            problems.add("limit")
            continue
        existing.append(Proposal(f"candidate-{len(existing)}", candidate, polygon, [view.id]))
    return problems
