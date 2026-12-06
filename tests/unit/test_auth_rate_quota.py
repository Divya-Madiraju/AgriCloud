"""Unit tests for auth_rate_quota validator (auth)."""

from __future__ import annotations

from data_engineering.validators.auth_rate_quota import validate_auth_rate_quota


def test_auth_rate_quota_valid_bounds() -> None:
    report = validate_auth_rate_quota({"rpm_limit": 50005.0, "token_ttl_sec": 43230.0})
    assert report.valid is True
    assert report.violations == []
    assert report.normalized["rpm_limit"] == 50005.0
    assert report.normalized["token_ttl_sec"] == 43230.0


def test_auth_rate_quota_missing_and_out_of_range() -> None:
    report = validate_auth_rate_quota({"rpm_limit": 100100.0})
    assert report.valid is False
    assert "out_of_range:rpm_limit" in report.violations
    assert "missing:token_ttl_sec" in report.violations


def test_auth_rate_quota_non_numeric_and_nan() -> None:
    report = validate_auth_rate_quota({"rpm_limit": "invalid", "token_ttl_sec": float("nan")})
    assert report.valid is False
    assert "non_numeric:rpm_limit" in report.violations
    assert "non_finite:token_ttl_sec" in report.violations
