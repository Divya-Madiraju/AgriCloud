"""Unit tests for water_pump_telemetry validator (water)."""

from __future__ import annotations

from data_engineering.validators.water_pump_telemetry import validate_water_pump_telemetry


def test_water_pump_telemetry_valid_bounds() -> None:
    report = validate_water_pump_telemetry({"current_amps": 50.0, "flow_l_min": 1000.0})
    assert report.valid is True
    assert report.violations == []
    assert report.normalized["current_amps"] == 50.0
    assert report.normalized["flow_l_min"] == 1000.0


def test_water_pump_telemetry_missing_and_out_of_range() -> None:
    report = validate_water_pump_telemetry({"current_amps": 200.0})
    assert report.valid is False
    assert "out_of_range:current_amps" in report.violations
    assert "missing:flow_l_min" in report.violations


def test_water_pump_telemetry_non_numeric_and_nan() -> None:
    report = validate_water_pump_telemetry({"current_amps": "invalid", "flow_l_min": float("nan")})
    assert report.valid is False
    assert "non_numeric:current_amps" in report.violations
    assert "non_finite:flow_l_min" in report.violations
