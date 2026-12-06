"""Unit tests for market_commodity validator (market)."""

from __future__ import annotations

from data_engineering.validators.market_commodity import validate_market_commodity


def test_market_commodity_valid_bounds() -> None:
    report = validate_market_commodity({"price_per_quintal": 25050.0, "volume_tons": 50000.0})
    assert report.valid is True
    assert report.violations == []
    assert report.normalized["price_per_quintal"] == 25050.0
    assert report.normalized["volume_tons"] == 50000.0


def test_market_commodity_missing_and_out_of_range() -> None:
    report = validate_market_commodity({"price_per_quintal": 50100.0})
    assert report.valid is False
    assert "out_of_range:price_per_quintal" in report.violations
    assert "missing:volume_tons" in report.violations


def test_market_commodity_non_numeric_and_nan() -> None:
    report = validate_market_commodity({"price_per_quintal": "invalid", "volume_tons": float("nan")})
    assert report.valid is False
    assert "non_numeric:price_per_quintal" in report.violations
    assert "non_finite:volume_tons" in report.violations
