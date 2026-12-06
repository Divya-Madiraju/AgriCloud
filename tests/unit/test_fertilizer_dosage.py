"""Unit tests for fertilizer_dosage validator (fertilizer)."""

from __future__ import annotations

from data_engineering.validators.fertilizer_dosage import validate_fertilizer_dosage


def test_fertilizer_dosage_valid_bounds() -> None:
    report = validate_fertilizer_dosage({"urea_kg_ha": 200.0, "dap_kg_ha": 150.0})
    assert report.valid is True
    assert report.violations == []
    assert report.normalized["urea_kg_ha"] == 200.0
    assert report.normalized["dap_kg_ha"] == 150.0


def test_fertilizer_dosage_missing_and_out_of_range() -> None:
    report = validate_fertilizer_dosage({"urea_kg_ha": 500.0})
    assert report.valid is False
    assert "out_of_range:urea_kg_ha" in report.violations
    assert "missing:dap_kg_ha" in report.violations


def test_fertilizer_dosage_non_numeric_and_nan() -> None:
    report = validate_fertilizer_dosage({"urea_kg_ha": "invalid", "dap_kg_ha": float("nan")})
    assert report.valid is False
    assert "non_numeric:urea_kg_ha" in report.violations
    assert "non_finite:dap_kg_ha" in report.violations
