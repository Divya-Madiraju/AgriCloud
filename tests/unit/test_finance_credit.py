"""Unit tests for finance_credit validator (finance)."""

from __future__ import annotations

from data_engineering.validators.finance_credit import validate_finance_credit


def test_finance_credit_valid_bounds() -> None:
    report = validate_finance_credit({"ltv_ratio": 0.5, "claim_trigger_mm": 250.0})
    assert report.valid is True
    assert report.violations == []
    assert report.normalized["ltv_ratio"] == 0.5
    assert report.normalized["claim_trigger_mm"] == 250.0


def test_finance_credit_missing_and_out_of_range() -> None:
    report = validate_finance_credit({"ltv_ratio": 101.0})
    assert report.valid is False
    assert "out_of_range:ltv_ratio" in report.violations
    assert "missing:claim_trigger_mm" in report.violations


def test_finance_credit_non_numeric_and_nan() -> None:
    report = validate_finance_credit({"ltv_ratio": "invalid", "claim_trigger_mm": float("nan")})
    assert report.valid is False
    assert "non_numeric:ltv_ratio" in report.violations
    assert "non_finite:claim_trigger_mm" in report.violations
