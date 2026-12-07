"""Rule-Based Data Quality Expectations & Persistence Engine."""

from __future__ import annotations

from typing import Any, Dict, List

from sqlalchemy.orm import Session

from backend.app.db.models.warehouse import DataQualityReport


def evaluate_expectations(
    rows: List[Dict[str, Any]],
    rules: List[Dict[str, Any]],
) -> Dict[str, Any]:
    """Evaluate declarative quality expectations against a tabular batch.

    Supported rule types:
      - {"type": "not_null", "column": "ph"}
      - {"type": "range", "column": "ph", "min": 2.5, "max": 10.5}
      - {"type": "allowed_values", "column": "crop", "values": ["rice", "wheat"]}
      - {"type": "unique", "column": "id"}
    """
    if not rows:
        return {
            "row_count": 0,
            "rules_passed": len(rules),
            "rules_failed": 0,
            "quality_score": 1.0,
            "passed": True,
            "rule_results": [{"rule": r, "passed": True, "failed_count": 0} for r in rules],
        }

    results: List[Dict[str, Any]] = []
    passed_count = 0
    failed_count = 0

    for rule in rules:
        rtype = rule.get("type")
        col = str(rule.get("column", ""))
        bad_rows = 0

        if rtype == "not_null":
            bad_rows = sum(1 for r in rows if r.get(col) in (None, ""))
        elif rtype == "range":
            lo = float(rule.get("min", float("-inf")))
            hi = float(rule.get("max", float("inf")))
            for r in rows:
                val = r.get(col)
                if val is None or val == "":
                    continue
                try:
                    num = float(val)
                except (TypeError, ValueError):
                    bad_rows += 1
                    continue
                if num < lo or num > hi:
                    bad_rows += 1
        elif rtype == "allowed_values":
            allowed = set(rule.get("values", []))
            bad_rows = sum(1 for r in rows if r.get(col) not in allowed)
        elif rtype == "unique":
            vals = [r.get(col) for r in rows if r.get(col) not in (None, "")]
            bad_rows = len(vals) - len(set(vals))
        else:
            bad_rows = 1

        ok = bad_rows == 0
        if ok:
            passed_count += 1
        else:
            failed_count += 1

        results.append(
            {
                "type": rtype,
                "column": col,
                "passed": ok,
                "failed_count": bad_rows,
            }
        )

    total_rules = max(1, len(rules))
    quality_score = round(passed_count / total_rules, 4)
    return {
        "row_count": len(rows),
        "rules_passed": passed_count,
        "rules_failed": failed_count,
        "quality_score": quality_score,
        "passed": failed_count == 0,
        "rule_results": results,
    }


def run_and_persist_quality_check(
    db: Session,
    tenant_id: str,
    dataset_name: str,
    domain: str,
    rows: List[Dict[str, Any]],
    rules: List[Dict[str, Any]],
) -> DataQualityReport:
    """Evaluate expectations and persist DataQualityReport to the database."""
    summary = evaluate_expectations(rows=rows, rules=rules)
    report = DataQualityReport(
        tenant_id=tenant_id,
        dataset_name=dataset_name,
        domain=domain,
        row_count=summary["row_count"],
        rules_passed=summary["rules_passed"],
        rules_failed=summary["rules_failed"],
        quality_score=summary["quality_score"],
        passed=summary["passed"],
        rule_results=summary["rule_results"],
    )
    db.add(report)
    db.commit()
    db.refresh(report)
    return report
