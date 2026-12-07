"""Regional Commodity Market Feed Connector & Normalizer."""

from __future__ import annotations

from typing import Any, Dict, List

from data_engineering.validation import ValidationResult, validate_tabular_records


def ingest_market_feed_records(records: List[Dict[str, Any]]) -> ValidationResult:
    """Validate and normalize external commodity market feed records."""
    normalized: List[Dict[str, Any]] = []
    for rec in records:
        normalized.append(
            {
                "commodity": str(rec.get("commodity", "")).strip().lower(),
                "market_hub": str(rec.get("market_hub", "")).strip(),
                "region": str(rec.get("region", "global")).strip(),
                "price_per_tonne": rec.get("price_per_tonne"),
                "currency": str(rec.get("currency", "USD")).upper(),
                "demand_index": rec.get("demand_index", 1.0),
            }
        )
    return validate_tabular_records(
        normalized,
        required_fields=["commodity", "market_hub", "price_per_tonne"],
        numeric_bounds={"price_per_tonne": (1.0, 100000.0), "demand_index": (0.1, 5.0)},
        defaults={"region": "global", "currency": "USD", "demand_index": 1.0},
    )
