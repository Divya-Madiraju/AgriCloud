"""Domain validator for water: Validate borewell pump current amps and flow L/min."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Dict, List, Tuple

BOUNDS: Dict[str, Tuple[float, float]] = {
    "current_amps": (0.0, 100.0),
    "flow_l_min": (0.0, 2000.0),
}


@dataclass(frozen=True)
class WaterPumpTelemetryReport:
    """Structured validation outcome for water_pump_telemetry telemetry/records."""

    valid: bool
    normalized: Dict[str, float]
    violations: List[str]


def validate_water_pump_telemetry(record: Dict[str, Any]) -> WaterPumpTelemetryReport:
    """Validate `current_amps` and `flow_l_min` bounds for water workflows."""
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

    return WaterPumpTelemetryReport(
        valid=len(violations) == 0,
        normalized=normalized,
        violations=violations,
    )
