"""Unit tests for soil_ph_npk validator (soil)."""

from __future__ import annotations

from data_engineering.validators.soil_ph_npk import validate_soil_ph_npk


def test_soil_ph_npk_valid_bounds() -> None:
    report = validate_soil_ph_npk({"ph": 6.5, "nitrogen_ppm": 250.0})
    assert report.valid is True
    assert report.violations == []
    assert report.normalized["ph"] == 6.5
    assert report.normalized["nitrogen_ppm"] == 250.0


def test_soil_ph_npk_missing_and_out_of_range() -> None:
    report = validate_soil_ph_npk({"ph": 109.5})
    assert report.valid is False
    assert "out_of_range:ph" in report.violations
    assert "missing:nitrogen_ppm" in report.violations


def test_soil_ph_npk_non_numeric_and_nan() -> None:
    report = validate_soil_ph_npk({"ph": "invalid", "nitrogen_ppm": float("nan")})
    assert report.valid is False
    assert "non_numeric:ph" in report.violations
    assert "non_finite:nitrogen_ppm" in report.violations
