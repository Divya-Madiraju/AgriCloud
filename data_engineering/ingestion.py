"""Reusable CSV and JSON ingestion pipelines for Soil, Weather, and Market datasets."""

from __future__ import annotations

import csv
import io
import json
from typing import Any, Dict, List

from data_engineering.validation import ValidationResult, validate_tabular_records

SOIL_REQUIRED = ["nitrogen_n", "phosphorus_p", "potassium_k", "ph"]
SOIL_BOUNDS = {
    "nitrogen_n": (0.0, 500.0),
    "phosphorus_p": (0.0, 500.0),
    "potassium_k": (0.0, 600.0),
    "ph": (2.5, 10.5),
    "organic_carbon_pct": (0.0, 15.0),
    "electrical_conductivity": (0.0, 20.0),
    "moisture_pct": (0.0, 100.0),
}
SOIL_DEFAULTS = {
    "organic_carbon_pct": 0.75,
    "electrical_conductivity": 0.45,
    "moisture_pct": 28.0,
    "soil_texture": "loamy",
}


def parse_csv_bytes(content: bytes) -> List[Dict[str, Any]]:
    """Decode UTF-8 CSV bytes into list of row dicts."""
    text = content.decode("utf-8-sig")
    reader = csv.DictReader(io.StringIO(text))
    return [dict(r) for r in reader]


def parse_json_bytes(content: bytes) -> List[Dict[str, Any]]:
    """Decode UTF-8 JSON array or object into list of row dicts."""
    payload = json.loads(content.decode("utf-8"))
    if isinstance(payload, list):
        return [dict(item) for item in payload]
    if isinstance(payload, dict) and "records" in payload:
        return [dict(item) for item in payload["records"]]
    raise ValueError("JSON payload must be a list of records or contain a 'records' array")


def ingest_soil_records(rows: List[Dict[str, Any]]) -> ValidationResult:
    """Validate and clean ingested soil lab records."""
    return validate_tabular_records(
        rows=rows,
        required_fields=SOIL_REQUIRED,
        numeric_bounds=SOIL_BOUNDS,
        defaults=SOIL_DEFAULTS,
    )
