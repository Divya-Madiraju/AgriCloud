"""Domain validator for satellite: Validate NDVI/EVI vegetation indices and cloud cover percentage."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Dict, List, Tuple

BOUNDS: Dict[str, Tuple[float, float]] = {
    "ndvi": (-1.0, 1.0),
    "cloud_cover_pct": (0.0, 100.0),
}


@dataclass(frozen=True)
class SatelliteNdviReport:
    """Structured validation outcome for satellite_ndvi telemetry/records."""

    valid: bool
    normalized: Dict[str, float]
    violations: List[str]


def validate_satellite_ndvi(record: Dict[str, Any]) -> SatelliteNdviReport:
    """Validate `ndvi` and `cloud_cover_pct` bounds for satellite workflows."""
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

    return SatelliteNdviReport(
        valid=len(violations) == 0,
        normalized=normalized,
        violations=violations,
    )
