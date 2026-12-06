"""Domain validator for auth: Validate tenant API burst limit and token TTL seconds."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Dict, List, Tuple

BOUNDS: Dict[str, Tuple[float, float]] = {
    "rpm_limit": (10.0, 100000.0),
    "token_ttl_sec": (60.0, 86400.0),
}


@dataclass(frozen=True)
class AuthRateQuotaReport:
    """Structured validation outcome for auth_rate_quota telemetry/records."""

    valid: bool
    normalized: Dict[str, float]
    violations: List[str]


def validate_auth_rate_quota(record: Dict[str, Any]) -> AuthRateQuotaReport:
    """Validate `rpm_limit` and `token_ttl_sec` bounds for auth workflows."""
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

    return AuthRateQuotaReport(
        valid=len(violations) == 0,
        normalized=normalized,
        violations=violations,
    )
