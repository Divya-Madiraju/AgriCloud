"""Unit tests for lakehouse_partition validator (lakehouse)."""

from __future__ import annotations

from data_engineering.validators.lakehouse_partition import validate_lakehouse_partition


def test_lakehouse_partition_valid_bounds() -> None:
    report = validate_lakehouse_partition({"row_count": 25000000.5, "parquet_mb": 5120.005})
    assert report.valid is True
    assert report.violations == []
    assert report.normalized["row_count"] == 25000000.5
    assert report.normalized["parquet_mb"] == 5120.005


def test_lakehouse_partition_missing_and_out_of_range() -> None:
    report = validate_lakehouse_partition({"row_count": 50000100.0})
    assert report.valid is False
    assert "out_of_range:row_count" in report.violations
    assert "missing:parquet_mb" in report.violations


def test_lakehouse_partition_non_numeric_and_nan() -> None:
    report = validate_lakehouse_partition({"row_count": "invalid", "parquet_mb": float("nan")})
    assert report.valid is False
    assert "non_numeric:row_count" in report.violations
    assert "non_finite:parquet_mb" in report.violations
