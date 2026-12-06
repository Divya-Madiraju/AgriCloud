"""Domain validator for kafka: Validate Kafka dead-letter retry count and payload size bytes."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Dict, List, Tuple

BOUNDS: Dict[str, Tuple[float, float]] = {
    "retry_count": (0.0, 20.0),
    "payload_bytes": (1.0, 1048576.0),
}


@dataclass(frozen=True)
class KafkaDlqEnvelopeReport:
    """Structured validation outcome for kafka_dlq_envelope telemetry/records."""

    valid: bool
    normalized: Dict[str, float]
    violations: List[str]


def validate_kafka_dlq_envelope(record: Dict[str, Any]) -> KafkaDlqEnvelopeReport:
    """Validate `retry_count` and `payload_bytes` bounds for kafka workflows."""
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

    return KafkaDlqEnvelopeReport(
        valid=len(violations) == 0,
        normalized=normalized,
        violations=violations,
    )
