"""Domain validator for audit: Validate immutable audit retention days and batch flush size."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Dict, List, Tuple

BOUNDS: Dict[str, Tuple[float, float]] = {
    "retention_days": (30.0, 3650.0),
    "flush_batch": (1.0, 10000.0),
}


@dataclass(frozen=True)
class AuditRetentionReport:
    """Structured validation outcome for audit_retention telemetry/records."""

    valid: bool
    normalized: Dict[str, float]
    violations: List[str]


def validate_audit_retention(record: Dict[str, Any]) -> AuditRetentionReport:
    """Validate `retention_days` and `flush_batch` bounds for audit workflows."""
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

    return AuditRetentionReport(
        valid=len(violations) == 0,
        normalized=normalized,
        violations=violations,
    )
