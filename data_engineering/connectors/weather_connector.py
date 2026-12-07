"""Configurable Weather Provider Connector (Open-Meteo / Offline Deterministic Fallback)."""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Any, Dict

from data_engineering.validation import validate_tabular_records


def normalize_open_meteo_payload(raw_payload: Dict[str, Any], region: str) -> Dict[str, Any]:
    """Normalize Open-Meteo style current weather payload into AgriCloud observation schema."""
    current = raw_payload.get("current", raw_payload)
    row = {
        "region": region,
        "temperature_c": float(current.get("temperature_2m", current.get("temperature_c", 25.0))),
        "humidity_pct": float(current.get("relative_humidity_2m", current.get("humidity_pct", 62.0))),
        "rainfall_mm": float(current.get("precipitation", current.get("rainfall_mm", 0.0))),
        "wind_speed_kmh": float(current.get("wind_speed_10m", current.get("wind_speed_kmh", 8.5))),
        "solar_radiation_mj": float(current.get("solar_radiation_mj", 18.5)),
        "provider": str(raw_payload.get("provider", "open-meteo")),
        "observed_at": datetime.now(timezone.utc).isoformat(),
    }
    res = validate_tabular_records(
        [row],
        required_fields=["region", "temperature_c", "humidity_pct"],
        numeric_bounds={
            "temperature_c": (-50.0, 65.0),
            "humidity_pct": (0.0, 100.0),
            "rainfall_mm": (0.0, 1000.0),
            "wind_speed_kmh": (0.0, 300.0),
        },
    )
    if not res.valid_rows:
        raise ValueError(f"Weather payload failed validation: {res.rejected_rows}")
    return res.valid_rows[0]
