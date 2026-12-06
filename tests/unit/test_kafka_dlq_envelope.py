"""Unit tests for kafka_dlq_envelope validator (kafka)."""

from __future__ import annotations

from data_engineering.validators.kafka_dlq_envelope import validate_kafka_dlq_envelope


def test_kafka_dlq_envelope_valid_bounds() -> None:
    report = validate_kafka_dlq_envelope({"retry_count": 10.0, "payload_bytes": 524288.5})
    assert report.valid is True
    assert report.violations == []
    assert report.normalized["retry_count"] == 10.0
    assert report.normalized["payload_bytes"] == 524288.5


def test_kafka_dlq_envelope_missing_and_out_of_range() -> None:
    report = validate_kafka_dlq_envelope({"retry_count": 120.0})
    assert report.valid is False
    assert "out_of_range:retry_count" in report.violations
    assert "missing:payload_bytes" in report.violations


def test_kafka_dlq_envelope_non_numeric_and_nan() -> None:
    report = validate_kafka_dlq_envelope({"retry_count": "invalid", "payload_bytes": float("nan")})
    assert report.valid is False
    assert "non_numeric:retry_count" in report.violations
    assert "non_finite:payload_bytes" in report.violations
