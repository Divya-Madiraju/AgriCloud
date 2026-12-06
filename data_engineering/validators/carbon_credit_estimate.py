"""Domain validator for sustainability: Validate soil organic carbon % and sequestration tCO2e/ha."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Dict, List, Tuple

BOUNDS: Dict[str, Tuple[float, float]] = {
    "soc_pct": (0.05, 15.0),
    "tco2e_per_ha": (0.0, 25.0),
}


@dataclass(frozen=True)
class CarbonCreditEstimateReport:
    """Structured validation outcome for carbon_credit_estimate telemetry/records."""

    valid: bool
    normalized: Dict[str, float]
    violations: List[str]


def validate_carbon_credit_estimate(record: Dict[str, Any]) -> CarbonCreditEstimateReport:
    """Validate `soc_pct` and `tco2e_per_ha` bounds for sustainability workflows."""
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

    return CarbonCreditEstimateReport(
        valid=len(violations) == 0,
        normalized=normalized,
        violations=violations,
    )
