"""Unit tests for carbon_credit_estimate validator (sustainability)."""

from __future__ import annotations

from data_engineering.validators.carbon_credit_estimate import validate_carbon_credit_estimate


def test_carbon_credit_estimate_valid_bounds() -> None:
    report = validate_carbon_credit_estimate({"soc_pct": 7.525, "tco2e_per_ha": 12.5})
    assert report.valid is True
    assert report.violations == []
    assert report.normalized["soc_pct"] == 7.525
    assert report.normalized["tco2e_per_ha"] == 12.5


def test_carbon_credit_estimate_missing_and_out_of_range() -> None:
    report = validate_carbon_credit_estimate({"soc_pct": 115.0})
    assert report.valid is False
    assert "out_of_range:soc_pct" in report.violations
    assert "missing:tco2e_per_ha" in report.violations


def test_carbon_credit_estimate_non_numeric_and_nan() -> None:
    report = validate_carbon_credit_estimate({"soc_pct": "invalid", "tco2e_per_ha": float("nan")})
    assert report.valid is False
    assert "non_numeric:soc_pct" in report.violations
    assert "non_finite:tco2e_per_ha" in report.violations
