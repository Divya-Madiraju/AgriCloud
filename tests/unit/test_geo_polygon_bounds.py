"""Unit tests for geo_polygon_bounds validator (geo)."""

from __future__ import annotations

from data_engineering.validators.geo_polygon_bounds import validate_geo_polygon_bounds


def test_geo_polygon_bounds_valid_bounds() -> None:
    report = validate_geo_polygon_bounds({"latitude": 0.0, "longitude": 0.0})
    assert report.valid is True
    assert report.violations == []
    assert report.normalized["latitude"] == 0.0
    assert report.normalized["longitude"] == 0.0


def test_geo_polygon_bounds_missing_and_out_of_range() -> None:
    report = validate_geo_polygon_bounds({"latitude": 190.0})
    assert report.valid is False
    assert "out_of_range:latitude" in report.violations
    assert "missing:longitude" in report.violations


def test_geo_polygon_bounds_non_numeric_and_nan() -> None:
    report = validate_geo_polygon_bounds({"latitude": "invalid", "longitude": float("nan")})
    assert report.valid is False
    assert "non_numeric:latitude" in report.violations
    assert "non_finite:longitude" in report.violations
