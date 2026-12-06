"""Unit tests for equipment_utilization validator (equipment)."""

from __future__ import annotations

from data_engineering.validators.equipment_utilization import validate_equipment_utilization


def test_equipment_utilization_valid_bounds() -> None:
    report = validate_equipment_utilization({"engine_hours": 25000.0, "fuel_l_per_hr": 40.25})
    assert report.valid is True
    assert report.violations == []
    assert report.normalized["engine_hours"] == 25000.0
    assert report.normalized["fuel_l_per_hr"] == 40.25


def test_equipment_utilization_missing_and_out_of_range() -> None:
    report = validate_equipment_utilization({"engine_hours": 50100.0})
    assert report.valid is False
    assert "out_of_range:engine_hours" in report.violations
    assert "missing:fuel_l_per_hr" in report.violations


def test_equipment_utilization_non_numeric_and_nan() -> None:
    report = validate_equipment_utilization({"engine_hours": "invalid", "fuel_l_per_hr": float("nan")})
    assert report.valid is False
    assert "non_numeric:engine_hours" in report.violations
    assert "non_finite:fuel_l_per_hr" in report.violations
