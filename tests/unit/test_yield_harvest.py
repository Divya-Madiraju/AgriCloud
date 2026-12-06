"""Unit tests for yield_harvest validator (yield)."""

from __future__ import annotations

from data_engineering.validators.yield_harvest import validate_yield_harvest


def test_yield_harvest_valid_bounds() -> None:
    report = validate_yield_harvest({"grain_moisture_pct": 22.5, "tons_per_ha": 15.0})
    assert report.valid is True
    assert report.violations == []
    assert report.normalized["grain_moisture_pct"] == 22.5
    assert report.normalized["tons_per_ha"] == 15.0


def test_yield_harvest_missing_and_out_of_range() -> None:
    report = validate_yield_harvest({"grain_moisture_pct": 140.0})
    assert report.valid is False
    assert "out_of_range:grain_moisture_pct" in report.violations
    assert "missing:tons_per_ha" in report.violations


def test_yield_harvest_non_numeric_and_nan() -> None:
    report = validate_yield_harvest({"grain_moisture_pct": "invalid", "tons_per_ha": float("nan")})
    assert report.valid is False
    assert "non_numeric:grain_moisture_pct" in report.violations
    assert "non_finite:tons_per_ha" in report.violations
