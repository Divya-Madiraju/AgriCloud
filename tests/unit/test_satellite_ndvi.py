"""Unit tests for satellite_ndvi validator (satellite)."""

from __future__ import annotations

from data_engineering.validators.satellite_ndvi import validate_satellite_ndvi


def test_satellite_ndvi_valid_bounds() -> None:
    report = validate_satellite_ndvi({"ndvi": 0.0, "cloud_cover_pct": 50.0})
    assert report.valid is True
    assert report.violations == []
    assert report.normalized["ndvi"] == 0.0
    assert report.normalized["cloud_cover_pct"] == 50.0


def test_satellite_ndvi_missing_and_out_of_range() -> None:
    report = validate_satellite_ndvi({"ndvi": 101.0})
    assert report.valid is False
    assert "out_of_range:ndvi" in report.violations
    assert "missing:cloud_cover_pct" in report.violations


def test_satellite_ndvi_non_numeric_and_nan() -> None:
    report = validate_satellite_ndvi({"ndvi": "invalid", "cloud_cover_pct": float("nan")})
    assert report.valid is False
    assert "non_numeric:ndvi" in report.violations
    assert "non_finite:cloud_cover_pct" in report.violations
