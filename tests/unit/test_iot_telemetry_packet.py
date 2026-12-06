"""Unit tests for iot_telemetry_packet validator (iot)."""

from __future__ import annotations

from data_engineering.validators.iot_telemetry_packet import validate_iot_telemetry_packet


def test_iot_telemetry_packet_valid_bounds() -> None:
    report = validate_iot_telemetry_packet({"battery_mv": 3350.0, "rssi_dbm": -70.0})
    assert report.valid is True
    assert report.violations == []
    assert report.normalized["battery_mv"] == 3350.0
    assert report.normalized["rssi_dbm"] == -70.0


def test_iot_telemetry_packet_missing_and_out_of_range() -> None:
    report = validate_iot_telemetry_packet({"battery_mv": 4400.0})
    assert report.valid is False
    assert "out_of_range:battery_mv" in report.violations
    assert "missing:rssi_dbm" in report.violations


def test_iot_telemetry_packet_non_numeric_and_nan() -> None:
    report = validate_iot_telemetry_packet({"battery_mv": "invalid", "rssi_dbm": float("nan")})
    assert report.valid is False
    assert "non_numeric:battery_mv" in report.violations
    assert "non_finite:rssi_dbm" in report.violations
