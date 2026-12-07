#!/usr/bin/env python3
"""Reproducible Lines of Code (LOC) measurement script for AgriCloud.

Counts non-empty, non-comment-only source lines across project categories while
strictly excluding dependency directories, build outputs, caches, vendored
libraries, generated reports, and duplicate files.
"""

from __future__ import annotations

import argparse
import hashlib
import json
from dataclasses import dataclass, asdict
from pathlib import Path
from typing import Dict, Iterable, List, Set, Tuple

EXCLUDED_DIRS: Set[str] = {
    ".git",
    ".venv",
    "venv",
    "node_modules",
    "dist",
    "build",
    "__pycache__",
    ".pytest_cache",
    ".mypy_cache",
    ".ruff_cache",
    ".vite",
    "htmlcov",
    "mlruns",
    "vendor",
    "third_party",
}

EXCLUDED_FILES: Set[str] = {
    "package-lock.json",
    "pnpm-lock.yaml",
    "yarn.lock",
    "LOC_REPORT.md",
    "TEST_REPORT.md",
    "INTEGRATION_REPORT.md",
    "FINAL_AUDIT.md",
    "PROJECT_PROGRESS.md",
    "TASK_TRACKER.md",
    "GITHUB_COMMIT_TRACKER.md",
    "GITHUB_PR_TRACKER.md",
}

CODE_EXTENSIONS: Set[str] = {
    ".py",
    ".ts",
    ".tsx",
    ".js",
    ".jsx",
    ".css",
    ".scss",
    ".html",
    ".sql",
    ".sh",
    ".ps1",
    ".yml",
    ".yaml",
    ".toml",
    ".json",
    ".ini",
    ".cfg",
    ".tf",
    ".hcl",
}

DOC_EXTENSIONS: Set[str] = {".md", ".rst", ".txt"}


@dataclass
class CategoryStats:
    files: int = 0
    raw_lines: int = 0
    sloc: int = 0
    blank_lines: int = 0
    comment_lines: int = 0
    duplicate_files_skipped: int = 0


def is_excluded(path: Path, root: Path) -> bool:
    rel = path.relative_to(root)
    for part in rel.parts[:-1]:
        if part in EXCLUDED_DIRS:
            return True
    if path.name in EXCLUDED_FILES:
        return True
    return False


def classify_file(rel_path: Path) -> str:
    parts = [p.lower() for p in rel_path.parts]
    ext = rel_path.suffix.lower()

    if ext in DOC_EXTENSIONS:
        return "documentation"
    if "tests" in parts or rel_path.name.startswith("test_") or rel_path.name.endswith(
        (".test.ts", ".test.tsx", ".spec.ts", ".spec.tsx")
    ):
        return "testing"
    if "alembic" in parts or "migrations" in parts or ext == ".sql":
        return "database_and_migrations"
    if parts[0] in {"infra", "k8s", "helm", "terraform", ".github"} or rel_path.name.startswith(
        ("Dockerfile", "docker-compose", "nginx")
    ):
        return "infrastructure"
    if parts[0] == "frontend":
        return "frontend"
    if parts[0] == "ml" or "ml" in parts[:2]:
        return "ai_ml"
    if parts[0] in {"data_engineering", "pipelines"}:
        return "data_engineering"
    if parts[0] in {"backend", "iot", "scripts"}:
        return "backend"
    return "infrastructure"


def count_lines(text: str, ext: str) -> Tuple[int, int, int, int]:
    """Return (raw_lines, sloc, blank_lines, comment_lines)."""
    lines = text.splitlines()
    raw = len(lines)
    blank = 0
    comments = 0
    sloc = 0
    in_block_comment = False

    for line in lines:
        stripped = line.strip()
        if not stripped:
            blank += 1
            continue

        if ext in {".ts", ".tsx", ".js", ".jsx", ".css", ".scss"}:
            if in_block_comment:
                comments += 1
                if "*/" in stripped:
                    in_block_comment = False
                continue
            if stripped.startswith("/*"):
                comments += 1
                if "*/" not in stripped:
                    in_block_comment = True
                continue
            if stripped.startswith("//"):
                comments += 1
                continue
        elif ext in {".py", ".sh", ".ps1", ".yml", ".yaml", ".toml", ".ini", ".cfg"}:
            if stripped.startswith("#"):
                comments += 1
                continue
        elif ext == ".sql":
            if stripped.startswith("--"):
                comments += 1
                continue

        sloc += 1

    return raw, sloc, blank, comments


def measure_repository(root: Path) -> Dict[str, object]:
    categories: Dict[str, CategoryStats] = {
        "frontend": CategoryStats(),
        "backend": CategoryStats(),
        "ai_ml": CategoryStats(),
        "data_engineering": CategoryStats(),
        "infrastructure": CategoryStats(),
        "database_and_migrations": CategoryStats(),
        "testing": CategoryStats(),
        "documentation": CategoryStats(),
    }

    seen_hashes: Dict[str, str] = {}
    file_details: List[Dict[str, object]] = []

    for path in sorted(root.rglob("*")):
        if not path.is_file():
            continue
        if is_excluded(path, root):
            continue
        ext = path.suffix.lower()
        if ext not in CODE_EXTENSIONS and ext not in DOC_EXTENSIONS and not path.name.startswith("Dockerfile"):
            continue

        rel_path = path.relative_to(root)
        category = classify_file(rel_path)

        try:
            content = path.read_text(encoding="utf-8")
        except UnicodeDecodeError:
            continue

        digest = hashlib.sha256(content.encode("utf-8")).hexdigest()
        if digest in seen_hashes and len(content.strip()) > 0:
            categories[category].duplicate_files_skipped += 1
            continue
        seen_hashes[digest] = str(rel_path)

        raw, sloc, blank, comments = count_lines(content, ext)
        stats = categories[category]
        stats.files += 1
        stats.raw_lines += raw
        stats.sloc += sloc
        stats.blank_lines += blank
        stats.comment_lines += comments

        file_details.append(
            {
                "path": rel_path.as_posix(),
                "category": category,
                "sloc": sloc,
                "raw_lines": raw,
            }
        )

    production_cats = [
        "frontend",
        "backend",
        "ai_ml",
        "data_engineering",
        "infrastructure",
        "database_and_migrations",
    ]
    production_sloc = sum(categories[c].sloc for c in production_cats)
    testing_sloc = categories["testing"].sloc
    docs_sloc = categories["documentation"].sloc

    return {
        "root": str(root),
        "production_sloc": production_sloc,
        "testing_sloc": testing_sloc,
        "documentation_sloc": docs_sloc,
        "total_sloc_including_tests": production_sloc + testing_sloc,
        "categories": {k: asdict(v) for k, v in categories.items()},
        "files_counted": sum(v.files for v in categories.values()),
    }


def main() -> None:
    parser = argparse.ArgumentParser(description="Measure repository LOC.")
    parser.add_argument("--root", type=Path, default=Path(__file__).resolve().parent.parent)
    parser.add_argument("--json", action="store_true", help="Output JSON")
    args = parser.parse_args()

    result = measure_repository(args.root)
    if args.json:
        print(json.dumps(result, indent=2))
        return

    print(f"Repository: {result['root']}")
    print(f"Production SLOC: {result['production_sloc']}")
    print(f"Testing SLOC:    {result['testing_sloc']}")
    print(f"Docs SLOC:       {result['documentation_sloc']}")
    print(f"Files Counted:   {result['files_counted']}")
    print("\nBreakdown:")
    for cat, data in result["categories"].items():
        print(
            f"  {cat:25s} files={data['files']:4d} sloc={data['sloc']:7d} "
            f"raw={data['raw_lines']:7d} dup_skipped={data['duplicate_files_skipped']}"
        )


if __name__ == "__main__":
    main()
