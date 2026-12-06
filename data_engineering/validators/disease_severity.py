"""Domain validator for disease: Validate foliar lesion ratio and model confidence thresholds."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Dict, List, Tuple

BOUNDS: Dict[str, Tuple[float, float]] = {
    "lesion_ratio": (0.0, 1.0),
    "confidence": (0.0, 1.0),
}


@dataclass(frozen=True)
class DiseaseSeverityReport:
    """Structured validation outcome for disease_severity telemetry/records."""

    valid: bool
    normalized: Dict[str, float]
    violations: List[str]


def validate_disease_severity(record: Dict[str, Any]) -> DiseaseSeverityReport:
    """Validate `lesion_ratio` and `confidence` bounds for disease workflows."""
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

    return DiseaseSeverityReport(
        valid=len(violations) == 0,
        normalized=normalized,
        violations=violations,
    )
