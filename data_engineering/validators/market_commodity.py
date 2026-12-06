"""Domain validator for market: Validate mandi spot price and daily traded volume bounds."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Dict, List, Tuple

BOUNDS: Dict[str, Tuple[float, float]] = {
    "price_per_quintal": (100.0, 50000.0),
    "volume_tons": (0.0, 100000.0),
}


@dataclass(frozen=True)
class MarketCommodityReport:
    """Structured validation outcome for market_commodity telemetry/records."""

    valid: bool
    normalized: Dict[str, float]
    violations: List[str]


def validate_market_commodity(record: Dict[str, Any]) -> MarketCommodityReport:
    """Validate `price_per_quintal` and `volume_tons` bounds for market workflows."""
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

    return MarketCommodityReport(
        valid=len(violations) == 0,
        normalized=normalized,
        violations=violations,
    )
