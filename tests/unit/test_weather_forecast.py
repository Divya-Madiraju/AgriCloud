"""Unit tests for weather_forecast validator (weather)."""

from __future__ import annotations

from data_engineering.validators.weather_forecast import validate_weather_forecast


def test_weather_forecast_valid_bounds() -> None:
    report = validate_weather_forecast({"temp_c": 12.5, "rainfall_mm": 300.0})
    assert report.valid is True
    assert report.violations == []
    assert report.normalized["temp_c"] == 12.5
    assert report.normalized["rainfall_mm"] == 300.0


def test_weather_forecast_missing_and_out_of_range() -> None:
    report = validate_weather_forecast({"temp_c": 155.0})
    assert report.valid is False
    assert "out_of_range:temp_c" in report.violations
    assert "missing:rainfall_mm" in report.violations


def test_weather_forecast_non_numeric_and_nan() -> None:
    report = validate_weather_forecast({"temp_c": "invalid", "rainfall_mm": float("nan")})
    assert report.valid is False
    assert "non_numeric:temp_c" in report.violations
    assert "non_finite:rainfall_mm" in report.violations
