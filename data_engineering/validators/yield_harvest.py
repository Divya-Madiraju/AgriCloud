"""Domain validator for yield: Validate harvested grain moisture and yield per hectare."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Dict, List, Tuple

BOUNDS: Dict[str, Tuple[float, float]] = {
    "grain_moisture_pct": (5.0, 40.0),
    "tons_per_ha": (0.0, 30.0),
}


@dataclass(frozen=True)
class YieldHarvestReport:
    """Structured validation outcome for yield_harvest telemetry/records."""

    valid: bool
    normalized: Dict[str, float]
    violations: List[str]


def validate_yield_harvest(record: Dict[str, Any]) -> YieldHarvestReport:
    """Validate `grain_moisture_pct` and `tons_per_ha` bounds for yield workflows."""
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

    return YieldHarvestReport(
        valid=len(violations) == 0,
        normalized=normalized,
        violations=violations,
    )
