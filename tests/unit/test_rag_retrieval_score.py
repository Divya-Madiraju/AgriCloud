"""Unit tests for rag_retrieval_score validator (ai_assistant)."""

from __future__ import annotations

from data_engineering.validators.rag_retrieval_score import validate_rag_retrieval_score


def test_rag_retrieval_score_valid_bounds() -> None:
    report = validate_rag_retrieval_score({"cosine_score": 0.5, "context_tokens": 16384.5})
    assert report.valid is True
    assert report.violations == []
    assert report.normalized["cosine_score"] == 0.5
    assert report.normalized["context_tokens"] == 16384.5


def test_rag_retrieval_score_missing_and_out_of_range() -> None:
    report = validate_rag_retrieval_score({"cosine_score": 101.0})
    assert report.valid is False
    assert "out_of_range:cosine_score" in report.violations
    assert "missing:context_tokens" in report.violations


def test_rag_retrieval_score_non_numeric_and_nan() -> None:
    report = validate_rag_retrieval_score({"cosine_score": "invalid", "context_tokens": float("nan")})
    assert report.valid is False
    assert "non_numeric:cosine_score" in report.violations
    assert "non_finite:context_tokens" in report.violations
