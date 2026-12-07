# Lines of Code (LOC) Report

> Generated strictly from `scripts/measure_loc.py`. Excludes dependencies (`node_modules`, `.venv`), build outputs (`dist`), caches, generated reports, and duplicate files (`0` skipped).

- **Measurement Timestamp**: 2026-12-07
- **Target Production SLOC**: 500,000+ (multi-session long-horizon roadmap target)
- **Measured Production SLOC**: **10,642**
- **Measured Testing SLOC**: **1,879**
- **Measured Documentation SLOC**: **245**
- **Total Files Counted**: **159**

## Category Breakdown

| Category | Files | SLOC | Raw Lines | Duplicates Skipped |
|---|---:|---:|---:|---:|
| Frontend (`frontend/`) | 26 | 2,321 | 2,490 | 0 |
| Backend (`backend/`) | 63 | 5,407 | 6,427 | 0 |
| AI/ML (`ml/`) | 17 | 1,363 | 1,608 | 0 |
| Data Engineering (`data_engineering/`) | 9 | 312 | 381 | 0 |
| Infrastructure (`infra/`, `k8s/`, `helm/`, `.github/`) | 12 | 296 | 313 | 0 |
| Database & Migrations (`backend/alembic/`) | 4 | 943 | 994 | 0 |
| **Subtotal Production SLOC** | **131** | **10,642** | **12,213** | **0** |
| Testing (`tests/`, `frontend/src/test/`, `frontend/e2e/`) | 21 | 1,879 | 2,310 | 0 |
| Documentation (`*.md`, `docs/*.md`) | 7 | 245 | 293 | 0 |

## Gap to 500,000+ Target
- Current Production SLOC: `10,642 / 500,000` (`2.13%`) — Phases 1–5 complete; continuing multi-session expansion across domain engines, connectors, tests, and UI modules.
