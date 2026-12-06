"""Domain validator for irrigation: Validate volumetric soil moisture and evapotranspiration deficit bounds."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Dict, List, Tuple

BOUNDS: Dict[str, Tuple[float, float]] = {
    "moisture_pct": (0.0, 100.0),
    "et0_mm_day": (0.0, 20.0),
}


@dataclass(frozen=True)
class IrrigationMoistureReport:
    """Structured validation outcome for irrigation_moisture telemetry/records."""

    valid: bool
    normalized: Dict[str, float]
    violations: List[str]


def validate_irrigation_moisture(record: Dict[str, Any]) -> IrrigationMoistureReport:
    """Validate `moisture_pct` and `et0_mm_day` bounds for irrigation workflows."""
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

    return IrrigationMoistureReport(
        valid=len(violations) == 0,
        normalized=normalized,
        violations=violations,
    )
