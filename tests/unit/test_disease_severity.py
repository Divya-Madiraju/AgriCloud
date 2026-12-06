"""Unit tests for disease_severity validator (disease)."""

from __future__ import annotations

from data_engineering.validators.disease_severity import validate_disease_severity


def test_disease_severity_valid_bounds() -> None:
    report = validate_disease_severity({"lesion_ratio": 0.5, "confidence": 0.5})
    assert report.valid is True
    assert report.violations == []
    assert report.normalized["lesion_ratio"] == 0.5
    assert report.normalized["confidence"] == 0.5


def test_disease_severity_missing_and_out_of_range() -> None:
    report = validate_disease_severity({"lesion_ratio": 101.0})
    assert report.valid is False
    assert "out_of_range:lesion_ratio" in report.violations
    assert "missing:confidence" in report.violations


def test_disease_severity_non_numeric_and_nan() -> None:
    report = validate_disease_severity({"lesion_ratio": "invalid", "confidence": float("nan")})
    assert report.valid is False
    assert "non_numeric:lesion_ratio" in report.violations
    assert "non_finite:confidence" in report.violations
