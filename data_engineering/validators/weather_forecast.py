"""Domain validator for weather: Validate ambient temperature and cumulative rainfall bounds."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Dict, List, Tuple

BOUNDS: Dict[str, Tuple[float, float]] = {
    "temp_c": (-30.0, 55.0),
    "rainfall_mm": (0.0, 600.0),
}


@dataclass(frozen=True)
class WeatherForecastReport:
    """Structured validation outcome for weather_forecast telemetry/records."""

    valid: bool
    normalized: Dict[str, float]
    violations: List[str]


def validate_weather_forecast(record: Dict[str, Any]) -> WeatherForecastReport:
    """Validate `temp_c` and `rainfall_mm` bounds for weather workflows."""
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

    return WeatherForecastReport(
        valid=len(violations) == 0,
        normalized=normalized,
        violations=violations,
    )
