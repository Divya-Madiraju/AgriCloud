"""Domain validator for crops: Validate growing degree days (GDD) and canopy height metrics."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Dict, List, Tuple

BOUNDS: Dict[str, Tuple[float, float]] = {
    "gdd_daily": (0.0, 45.0),
    "canopy_cm": (0.0, 450.0),
}


@dataclass(frozen=True)
class CropGddReport:
    """Structured validation outcome for crop_gdd telemetry/records."""

    valid: bool
    normalized: Dict[str, float]
    violations: List[str]


def validate_crop_gdd(record: Dict[str, Any]) -> CropGddReport:
    """Validate `gdd_daily` and `canopy_cm` bounds for crops workflows."""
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

    return CropGddReport(
        valid=len(violations) == 0,
        normalized=normalized,
        violations=violations,
    )
