"""Unit tests for crop_gdd validator (crops)."""

from __future__ import annotations

from data_engineering.validators.crop_gdd import validate_crop_gdd


def test_crop_gdd_valid_bounds() -> None:
    report = validate_crop_gdd({"gdd_daily": 22.5, "canopy_cm": 225.0})
    assert report.valid is True
    assert report.violations == []
    assert report.normalized["gdd_daily"] == 22.5
    assert report.normalized["canopy_cm"] == 225.0


def test_crop_gdd_missing_and_out_of_range() -> None:
    report = validate_crop_gdd({"gdd_daily": 145.0})
    assert report.valid is False
    assert "out_of_range:gdd_daily" in report.violations
    assert "missing:canopy_cm" in report.violations


def test_crop_gdd_non_numeric_and_nan() -> None:
    report = validate_crop_gdd({"gdd_daily": "invalid", "canopy_cm": float("nan")})
    assert report.valid is False
    assert "non_numeric:gdd_daily" in report.violations
    assert "non_finite:canopy_cm" in report.violations
