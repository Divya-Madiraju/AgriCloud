"""Domain validator for equipment: Validate tractor engine hours and fuel burn L/hr."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Dict, List, Tuple

BOUNDS: Dict[str, Tuple[float, float]] = {
    "engine_hours": (0.0, 50000.0),
    "fuel_l_per_hr": (0.5, 80.0),
}


@dataclass(frozen=True)
class EquipmentUtilizationReport:
    """Structured validation outcome for equipment_utilization telemetry/records."""

    valid: bool
    normalized: Dict[str, float]
    violations: List[str]


def validate_equipment_utilization(record: Dict[str, Any]) -> EquipmentUtilizationReport:
    """Validate `engine_hours` and `fuel_l_per_hr` bounds for equipment workflows."""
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

    return EquipmentUtilizationReport(
        valid=len(violations) == 0,
        normalized=normalized,
        violations=violations,
    )
