"""Domain validator for ai_assistant: Validate RAG chunk cosine similarity and token budget."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Dict, List, Tuple

BOUNDS: Dict[str, Tuple[float, float]] = {
    "cosine_score": (0.0, 1.0),
    "context_tokens": (1.0, 32768.0),
}


@dataclass(frozen=True)
class RagRetrievalScoreReport:
    """Structured validation outcome for rag_retrieval_score telemetry/records."""

    valid: bool
    normalized: Dict[str, float]
    violations: List[str]


def validate_rag_retrieval_score(record: Dict[str, Any]) -> RagRetrievalScoreReport:
    """Validate `cosine_score` and `context_tokens` bounds for ai_assistant workflows."""
    violations: List[str] = []
    normalized: Dict[str, float] = {}

    for field, (lo, hi) in BOUNDS.items():
        raw = record.get(field)
        if raw is None:
            violations.append(f"missing:{field}")
            continue
        try:
            val = float(raw)
        except (TypeError, ValueError):
            violations.append(f"non_numeric:{field}")
            continue
        if val != val or val in (float("inf"), float("-inf")):
            violations.append(f"non_finite:{field}")
            continue
        if val < lo or val > hi:
            violations.append(f"out_of_range:{field}")
            continue
        normalized[field] = round(val, 4)

    return RagRetrievalScoreReport(
        valid=len(violations) == 0,
        normalized=normalized,
        violations=violations,
    )
