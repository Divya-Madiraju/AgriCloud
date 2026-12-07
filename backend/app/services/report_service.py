"""Exportable Analytics Report Formatting (Markdown & CSV)."""

from __future__ import annotations

import csv
import io
from typing import Any, Dict


def format_report_markdown(title: str, report_id: str, payload: Dict[str, Any]) -> str:
    """Render an analytics report payload as structured Markdown."""
    lines = [
        f"# {title}",
        "",
        f"- **Report ID**: `{report_id}`",
        "",
        "## Metrics Summary",
        "",
        "| Metric | Value |",
        "|---|---:|",
    ]
    for k, v in payload.items():
        lines.append(f"| {k} | {v} |")
    lines.append("")
    return "\n".join(lines)


def format_report_csv(payload: Dict[str, Any]) -> str:
    """Render a flat analytics report payload as CSV."""
    buf = io.StringIO()
    writer = csv.writer(buf)
    writer.writerow(["metric", "value"])
    for k, v in payload.items():
        writer.writerow([k, v])
    return buf.getvalue()
