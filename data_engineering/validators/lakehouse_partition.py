"""Domain validator for lakehouse: Validate Medallion lake partition row count and size MB."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Dict, List, Tuple

BOUNDS: Dict[str, Tuple[float, float]] = {
    "row_count": (1.0, 50000000.0),
    "parquet_mb": (0.01, 10240.0),
}


@dataclass(frozen=True)
class LakehousePartitionReport:
    """Structured validation outcome for lakehouse_partition telemetry/records."""

    valid: bool
    normalized: Dict[str, float]
    violations: List[str]


def validate_lakehouse_partition(record: Dict[str, Any]) -> LakehousePartitionReport:
    """Validate `row_count` and `parquet_mb` bounds for lakehouse workflows."""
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

    return LakehousePartitionReport(
        valid=len(violations) == 0,
        normalized=normalized,
        violations=violations,
    )
