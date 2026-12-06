"""Domain validator for fertilizer: Validate urea and DAP application dosage per hectare."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Dict, List, Tuple

BOUNDS: Dict[str, Tuple[float, float]] = {
    "urea_kg_ha": (0.0, 400.0),
    "dap_kg_ha": (0.0, 300.0),
}


@dataclass(frozen=True)
class FertilizerDosageReport:
    """Structured validation outcome for fertilizer_dosage telemetry/records."""

    valid: bool
    normalized: Dict[str, float]
    violations: List[str]


def validate_fertilizer_dosage(record: Dict[str, Any]) -> FertilizerDosageReport:
    """Validate `urea_kg_ha` and `dap_kg_ha` bounds for fertilizer workflows."""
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

    return FertilizerDosageReport(
        valid=len(violations) == 0,
        normalized=normalized,
        violations=violations,
    )
