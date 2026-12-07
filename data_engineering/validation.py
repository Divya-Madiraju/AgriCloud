"""Schema validation, duplicate detection, missing-value handling, and quality scoring."""

from __future__ import annotations

import hashlib
import json
from dataclasses import dataclass
from typing import Any, Dict, Iterable, List, Set, Tuple


@dataclass
class ValidationResult:
    valid_rows: List[Dict[str, Any]]
    rejected_rows: List[Dict[str, Any]]
    duplicates_removed: int
    missing_values_imputed: int
    quality_score: float


def validate_tabular_records(
    rows: Iterable[Dict[str, Any]],
    required_fields: List[str],
    numeric_bounds: Dict[str, Tuple[float, float]] | None = None,
    defaults: Dict[str, Any] | None = None,
) -> ValidationResult:
    """Validate, deduplicate, impute missing optional fields, and score dataset quality."""
    numeric_bounds = numeric_bounds or {}
    defaults = defaults or {}

    seen_hashes: Set[str] = set()
    valid_rows: List[Dict[str, Any]] = []
    rejected_rows: List[Dict[str, Any]] = []
    duplicates = 0
    imputed = 0
    total = 0

    for raw_row in rows:
        total += 1
        row = dict(raw_row)

        canonical = json.dumps(row, sort_keys=True, default=str)
        digest = hashlib.sha256(canonical.encode("utf-8")).hexdigest()
        if digest in seen_hashes:
            duplicates += 1
            continue
        seen_hashes.add(digest)

        missing_req = [f for f in required_fields if row.get(f) in (None, "")]
        if missing_req:
            rejected_rows.append({"row": row, "reason": f"Missing required fields: {missing_req}"})
            continue

        for key, default_val in defaults.items():
            if row.get(key) in (None, ""):
                row[key] = default_val
                imputed += 1

        bound_error = None
        for col, (lo, hi) in numeric_bounds.items():
            if col in row and row[col] is not None:
                try:
                    val = float(row[col])
                except (TypeError, ValueError):
                    bound_error = f"Non-numeric value for {col}"
                    break
                if val < lo or val > hi:
                    bound_error = f"{col}={val} out of range [{lo}, {hi}]"
                    break
                row[col] = val

        if bound_error:
            rejected_rows.append({"row": row, "reason": bound_error})
            continue

        valid_rows.append(row)

    if total == 0:
        quality = 1.0
    else:
        validity_ratio = len(valid_rows) / total
        imputation_penalty = min(0.25, (imputed / max(1, total * max(1, len(defaults)))) * 0.25)
        quality = round(max(0.0, validity_ratio - imputation_penalty), 4)

    return ValidationResult(
        valid_rows=valid_rows,
        rejected_rows=rejected_rows,
        duplicates_removed=duplicates,
        missing_values_imputed=imputed,
        quality_score=quality,
    )
