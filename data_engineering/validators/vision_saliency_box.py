"""Domain validator for vision: Validate spatial CNN bounding box normalized coordinates."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Dict, List, Tuple

BOUNDS: Dict[str, Tuple[float, float]] = {
    "box_area_ratio": (0.0, 1.0),
    "saliency_peak": (0.0, 1.0),
}


@dataclass(frozen=True)
class VisionSaliencyBoxReport:
    """Structured validation outcome for vision_saliency_box telemetry/records."""

    valid: bool
    normalized: Dict[str, float]
    violations: List[str]


def validate_vision_saliency_box(record: Dict[str, Any]) -> VisionSaliencyBoxReport:
    """Validate `box_area_ratio` and `saliency_peak` bounds for vision workflows."""
    violations: List[str] = []
    normalized: Dict[str, float] = {}

    for field, (lo, hi) in BOUNDS.items():
        raw = record.get(field)
        if raw is None:
            violations.append(f"missing:{field}")
            continue
        try:
            val = float(raw)
        except (TypeError, ValueError):
            violations.append(f"non_numeric:{field}")
            continue
        if val != val or val in (float("inf"), float("-inf")):
            violations.append(f"non_finite:{field}")
            continue
        if val < lo or val > hi:
            violations.append(f"out_of_range:{field}")
            continue
        normalized[field] = round(val, 4)

    return VisionSaliencyBoxReport(
        valid=len(violations) == 0,
        normalized=normalized,
        violations=violations,
    )
