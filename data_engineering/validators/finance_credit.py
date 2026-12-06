"""Domain validator for finance: Validate micro-credit LTV ratio and parametric rainfall trigger."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Dict, List, Tuple

BOUNDS: Dict[str, Tuple[float, float]] = {
    "ltv_ratio": (0.0, 1.0),
    "claim_trigger_mm": (0.0, 500.0),
}


@dataclass(frozen=True)
class FinanceCreditReport:
    """Structured validation outcome for finance_credit telemetry/records."""

    valid: bool
    normalized: Dict[str, float]
    violations: List[str]


def validate_finance_credit(record: Dict[str, Any]) -> FinanceCreditReport:
    """Validate `ltv_ratio` and `claim_trigger_mm` bounds for finance workflows."""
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

    return FinanceCreditReport(
        valid=len(violations) == 0,
        normalized=normalized,
        violations=violations,
    )
