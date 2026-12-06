"""Domain validator for airflow: Validate Airflow DAG task duration and SLA miss ratio."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Dict, List, Tuple

BOUNDS: Dict[str, Tuple[float, float]] = {
    "duration_sec": (0.0, 43200.0),
    "sla_miss_ratio": (0.0, 1.0),
}


@dataclass(frozen=True)
class AirflowDagSlaReport:
    """Structured validation outcome for airflow_dag_sla telemetry/records."""

    valid: bool
    normalized: Dict[str, float]
    violations: List[str]


def validate_airflow_dag_sla(record: Dict[str, Any]) -> AirflowDagSlaReport:
    """Validate `duration_sec` and `sla_miss_ratio` bounds for airflow workflows."""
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

    return AirflowDagSlaReport(
        valid=len(violations) == 0,
        normalized=normalized,
        violations=violations,
    )
