"""Domain validator for supply: Validate cold-storage chamber temperature and relative humidity."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Dict, List, Tuple

BOUNDS: Dict[str, Tuple[float, float]] = {
    "chamber_temp_c": (-25.0, 25.0),
    "humidity_pct": (10.0, 100.0),
}


@dataclass(frozen=True)
class SupplyColdchainReport:
    """Structured validation outcome for supply_coldchain telemetry/records."""

    valid: bool
    normalized: Dict[str, float]
    violations: List[str]


def validate_supply_coldchain(record: Dict[str, Any]) -> SupplyColdchainReport:
    """Validate `chamber_temp_c` and `humidity_pct` bounds for supply workflows."""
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

    return SupplyColdchainReport(
        valid=len(violations) == 0,
        normalized=normalized,
        violations=violations,
    )
