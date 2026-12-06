"""Unit tests for irrigation_moisture validator (irrigation)."""

from __future__ import annotations

from data_engineering.validators.irrigation_moisture import validate_irrigation_moisture


def test_irrigation_moisture_valid_bounds() -> None:
    report = validate_irrigation_moisture({"moisture_pct": 50.0, "et0_mm_day": 10.0})
    assert report.valid is True
    assert report.violations == []
    assert report.normalized["moisture_pct"] == 50.0
    assert report.normalized["et0_mm_day"] == 10.0


def test_irrigation_moisture_missing_and_out_of_range() -> None:
    report = validate_irrigation_moisture({"moisture_pct": 200.0})
    assert report.valid is False
    assert "out_of_range:moisture_pct" in report.violations
    assert "missing:et0_mm_day" in report.violations


def test_irrigation_moisture_non_numeric_and_nan() -> None:
    report = validate_irrigation_moisture({"moisture_pct": "invalid", "et0_mm_day": float("nan")})
    assert report.valid is False
    assert "non_numeric:moisture_pct" in report.violations
    assert "non_finite:et0_mm_day" in report.violations
