"""Unit tests for feature_store_freshness validator (feature_store)."""

from __future__ import annotations

from data_engineering.validators.feature_store_freshness import validate_feature_store_freshness


def test_feature_store_freshness_valid_bounds() -> None:
    report = validate_feature_store_freshness({"staleness_sec": 43200.0, "null_fraction": 0.5})
    assert report.valid is True
    assert report.violations == []
    assert report.normalized["staleness_sec"] == 43200.0
    assert report.normalized["null_fraction"] == 0.5


def test_feature_store_freshness_missing_and_out_of_range() -> None:
    report = validate_feature_store_freshness({"staleness_sec": 86500.0})
    assert report.valid is False
    assert "out_of_range:staleness_sec" in report.violations
    assert "missing:null_fraction" in report.violations


def test_feature_store_freshness_non_numeric_and_nan() -> None:
    report = validate_feature_store_freshness({"staleness_sec": "invalid", "null_fraction": float("nan")})
    assert report.valid is False
    assert "non_numeric:staleness_sec" in report.violations
    assert "non_finite:null_fraction" in report.violations
