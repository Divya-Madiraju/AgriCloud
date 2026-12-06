"""Unit tests for audit_retention validator (audit)."""

from __future__ import annotations

from data_engineering.validators.audit_retention import validate_audit_retention


def test_audit_retention_valid_bounds() -> None:
    report = validate_audit_retention({"retention_days": 1840.0, "flush_batch": 5000.5})
    assert report.valid is True
    assert report.violations == []
    assert report.normalized["retention_days"] == 1840.0
    assert report.normalized["flush_batch"] == 5000.5


def test_audit_retention_missing_and_out_of_range() -> None:
    report = validate_audit_retention({"retention_days": 3750.0})
    assert report.valid is False
    assert "out_of_range:retention_days" in report.violations
    assert "missing:flush_batch" in report.violations


def test_audit_retention_non_numeric_and_nan() -> None:
    report = validate_audit_retention({"retention_days": "invalid", "flush_batch": float("nan")})
    assert report.valid is False
    assert "non_numeric:retention_days" in report.violations
    assert "non_finite:flush_batch" in report.violations
