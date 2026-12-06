"""Domain validator for geo: Validate farm parcel latitude and longitude WGS84 bounds."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Dict, List, Tuple

BOUNDS: Dict[str, Tuple[float, float]] = {
    "latitude": (-90.0, 90.0),
    "longitude": (-180.0, 180.0),
}


@dataclass(frozen=True)
class GeoPolygonBoundsReport:
    """Structured validation outcome for geo_polygon_bounds telemetry/records."""

    valid: bool
    normalized: Dict[str, float]
    violations: List[str]


def validate_geo_polygon_bounds(record: Dict[str, Any]) -> GeoPolygonBoundsReport:
    """Validate `latitude` and `longitude` bounds for geo workflows."""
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

    return GeoPolygonBoundsReport(
        valid=len(violations) == 0,
        normalized=normalized,
        violations=violations,
    )
