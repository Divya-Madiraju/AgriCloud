"""Dataset Profiling & Schema Inference Engine."""

from __future__ import annotations

import math
from typing import Any, Dict, List


def _is_number(val: Any) -> bool:
    if isinstance(val, bool) or val is None or val == "":
        return False
    try:
        num = float(val)
        return not math.isnan(num) and not math.isinf(num)
    except (TypeError, ValueError):
        return False


def profile_dataset(rows: List[Dict[str, Any]]) -> Dict[str, Any]:
    """Infer column types and compute null rates, cardinality, and numeric summary stats."""
    if not rows:
        return {"row_count": 0, "column_count": 0, "columns": {}}

    columns: List[str] = sorted({k for r in rows for k in r.keys()})
    total = len(rows)
    col_profiles: Dict[str, Any] = {}

    for col in columns:
        values = [r.get(col) for r in rows]
        non_null = [v for v in values if v is not None and v != ""]
        null_count = total - len(non_null)
        distinct_count = len({str(v) for v in non_null})

        numeric_vals = [float(v) for v in non_null if _is_number(v)]
        if non_null and len(numeric_vals) == len(non_null):
            n = len(numeric_vals)
            mean_v = sum(numeric_vals) / n
            var_v = sum((x - mean_v) ** 2 for x in numeric_vals) / max(1, n)
            std_v = math.sqrt(var_v)
            sorted_v = sorted(numeric_vals)
            median_v = sorted_v[n // 2] if n % 2 == 1 else (sorted_v[n // 2 - 1] + sorted_v[n // 2]) / 2.0
            col_profiles[col] = {
                "inferred_type": "numeric",
                "non_null_count": n,
                "null_rate": round(null_count / total, 4),
                "distinct_count": distinct_count,
                "min": round(min(numeric_vals), 4),
                "max": round(max(numeric_vals), 4),
                "mean": round(mean_v, 4),
                "median": round(median_v, 4),
                "std": round(std_v, 4),
            }
        else:
            col_profiles[col] = {
                "inferred_type": "categorical",
                "non_null_count": len(non_null),
                "null_rate": round(null_count / total, 4),
                "distinct_count": distinct_count,
                "sample_values": [str(v) for v in non_null[:5]],
            }

    return {
        "row_count": total,
        "column_count": len(columns),
        "columns": col_profiles,
    }
