"""Unit tests for vision_saliency_box validator (vision)."""

from __future__ import annotations

from data_engineering.validators.vision_saliency_box import validate_vision_saliency_box


def test_vision_saliency_box_valid_bounds() -> None:
    report = validate_vision_saliency_box({"box_area_ratio": 0.5, "saliency_peak": 0.5})
    assert report.valid is True
    assert report.violations == []
    assert report.normalized["box_area_ratio"] == 0.5
    assert report.normalized["saliency_peak"] == 0.5


def test_vision_saliency_box_missing_and_out_of_range() -> None:
    report = validate_vision_saliency_box({"box_area_ratio": 101.0})
    assert report.valid is False
    assert "out_of_range:box_area_ratio" in report.violations
    assert "missing:saliency_peak" in report.violations


def test_vision_saliency_box_non_numeric_and_nan() -> None:
    report = validate_vision_saliency_box({"box_area_ratio": "invalid", "saliency_peak": float("nan")})
    assert report.valid is False
    assert "non_numeric:box_area_ratio" in report.violations
    assert "non_finite:saliency_peak" in report.violations
