"""Unit tests for airflow_dag_sla validator (airflow)."""

from __future__ import annotations

from data_engineering.validators.airflow_dag_sla import validate_airflow_dag_sla


def test_airflow_dag_sla_valid_bounds() -> None:
    report = validate_airflow_dag_sla({"duration_sec": 21600.0, "sla_miss_ratio": 0.5})
    assert report.valid is True
    assert report.violations == []
    assert report.normalized["duration_sec"] == 21600.0
    assert report.normalized["sla_miss_ratio"] == 0.5


def test_airflow_dag_sla_missing_and_out_of_range() -> None:
    report = validate_airflow_dag_sla({"duration_sec": 43300.0})
    assert report.valid is False
    assert "out_of_range:duration_sec" in report.violations
    assert "missing:sla_miss_ratio" in report.violations


def test_airflow_dag_sla_non_numeric_and_nan() -> None:
    report = validate_airflow_dag_sla({"duration_sec": "invalid", "sla_miss_ratio": float("nan")})
    assert report.valid is False
    assert "non_numeric:duration_sec" in report.violations
    assert "non_finite:sla_miss_ratio" in report.violations
