"""Unit tests for supply_coldchain validator (supply)."""

from __future__ import annotations

from data_engineering.validators.supply_coldchain import validate_supply_coldchain


def test_supply_coldchain_valid_bounds() -> None:
    report = validate_supply_coldchain({"chamber_temp_c": 0.0, "humidity_pct": 55.0})
    assert report.valid is True
    assert report.violations == []
    assert report.normalized["chamber_temp_c"] == 0.0
    assert report.normalized["humidity_pct"] == 55.0


def test_supply_coldchain_missing_and_out_of_range() -> None:
    report = validate_supply_coldchain({"chamber_temp_c": 125.0})
    assert report.valid is False
    assert "out_of_range:chamber_temp_c" in report.violations
    assert "missing:humidity_pct" in report.violations


def test_supply_coldchain_non_numeric_and_nan() -> None:
    report = validate_supply_coldchain({"chamber_temp_c": "invalid", "humidity_pct": float("nan")})
    assert report.valid is False
    assert "non_numeric:chamber_temp_c" in report.violations
    assert "non_finite:humidity_pct" in report.violations
