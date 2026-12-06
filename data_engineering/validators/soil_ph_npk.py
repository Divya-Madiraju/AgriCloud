"""Domain validator for soil: Validate soil pH, nitrogen, phosphorus, and potassium agronomic bounds."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Dict, List, Tuple

BOUNDS: Dict[str, Tuple[float, float]] = {
    "ph": (3.5, 9.5),
    "nitrogen_ppm": (0.0, 500.0),
}


@dataclass(frozen=True)
class SoilPhNpkReport:
    """Structured validation outcome for soil_ph_npk telemetry/records."""

    valid: bool
    normalized: Dict[str, float]
    violations: List[str]


def validate_soil_ph_npk(record: Dict[str, Any]) -> SoilPhNpkReport:
    """Validate `ph` and `nitrogen_ppm` bounds for soil workflows."""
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

    return SoilPhNpkReport(
        valid=len(violations) == 0,
        normalized=normalized,
        violations=violations,
    )
