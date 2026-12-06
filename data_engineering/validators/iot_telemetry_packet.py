"""Domain validator for iot: Validate IoT sensor battery voltage and RSSI signal bounds."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Dict, List, Tuple

BOUNDS: Dict[str, Tuple[float, float]] = {
    "battery_mv": (2400.0, 4300.0),
    "rssi_dbm": (-120.0, -20.0),
}


@dataclass(frozen=True)
class IotTelemetryPacketReport:
    """Structured validation outcome for iot_telemetry_packet telemetry/records."""

    valid: bool
    normalized: Dict[str, float]
    violations: List[str]


def validate_iot_telemetry_packet(record: Dict[str, Any]) -> IotTelemetryPacketReport:
    """Validate `battery_mv` and `rssi_dbm` bounds for iot workflows."""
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

    return IotTelemetryPacketReport(
        valid=len(violations) == 0,
        normalized=normalized,
        violations=violations,
    )
