"""Domain validator for feature_store: Validate feature store staleness SLA and null fraction."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Dict, List, Tuple

BOUNDS: Dict[str, Tuple[float, float]] = {
    "staleness_sec": (0.0, 86400.0),
    "null_fraction": (0.0, 1.0),
}


@dataclass(frozen=True)
class FeatureStoreFreshnessReport:
    """Structured validation outcome for feature_store_freshness telemetry/records."""

    valid: bool
    normalized: Dict[str, float]
    violations: List[str]


def validate_feature_store_freshness(record: Dict[str, Any]) -> FeatureStoreFreshnessReport:
    """Validate `staleness_sec` and `null_fraction` bounds for feature_store workflows."""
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

    return FeatureStoreFreshnessReport(
        valid=len(violations) == 0,
        normalized=normalized,
        violations=violations,
    )
