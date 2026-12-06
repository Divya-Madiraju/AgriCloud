"""Domain validator for mlops: Validate PSI drift score and KS p-value monitoring thresholds."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Dict, List, Tuple

BOUNDS: Dict[str, Tuple[float, float]] = {
    "psi_score": (0.0, 5.0),
    "ks_p_value": (0.0, 1.0),
}


@dataclass(frozen=True)
class MlDriftPsiReport:
    """Structured validation outcome for ml_drift_psi telemetry/records."""

    valid: bool
    normalized: Dict[str, float]
    violations: List[str]


def validate_ml_drift_psi(record: Dict[str, Any]) -> MlDriftPsiReport:
    """Validate `psi_score` and `ks_p_value` bounds for mlops workflows."""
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

    return MlDriftPsiReport(
        valid=len(violations) == 0,
        normalized=normalized,
        violations=violations,
    )
