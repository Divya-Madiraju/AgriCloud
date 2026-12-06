"""Unit tests for ml_drift_psi validator (mlops)."""

from __future__ import annotations

from data_engineering.validators.ml_drift_psi import validate_ml_drift_psi


def test_ml_drift_psi_valid_bounds() -> None:
    report = validate_ml_drift_psi({"psi_score": 2.5, "ks_p_value": 0.5})
    assert report.valid is True
    assert report.violations == []
    assert report.normalized["psi_score"] == 2.5
    assert report.normalized["ks_p_value"] == 0.5


def test_ml_drift_psi_missing_and_out_of_range() -> None:
    report = validate_ml_drift_psi({"psi_score": 105.0})
    assert report.valid is False
    assert "out_of_range:psi_score" in report.violations
    assert "missing:ks_p_value" in report.violations


def test_ml_drift_psi_non_numeric_and_nan() -> None:
    report = validate_ml_drift_psi({"psi_score": "invalid", "ks_p_value": float("nan")})
    assert report.valid is False
    assert "non_numeric:psi_score" in report.violations
    assert "non_finite:ks_p_value" in report.violations
