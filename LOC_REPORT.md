# Lines of Code (LOC) Report

> Generated strictly from `scripts/measure_loc.py`. Excludes dependencies (`node_modules`, `.venv`), build outputs (`dist`), caches, generated reports, and duplicate files (`0` skipped).

- **Measurement Timestamp**: 2026-12-07
- **Target Production SLOC**: 500,000+ (multi-session roadmap target)
- **Measured Production SLOC**: **9,736**
- **Measured Testing SLOC**: **1,660**
- **Measured Documentation SLOC**: **230** (plus Phase 4 doc updates)
- **Total Files Counted**: **148**

## Category Breakdown

| Category | Files | SLOC | Raw Lines | Duplicates Skipped |
|---|---:|---:|---:|---:|
| Frontend (`frontend/`) | 25 | 2,090 | 2,244 | 0 |
| Backend (`backend/`) | 60 | 4,858 | 5,792 | 0 |
| AI/ML (`ml/`) | 17 | 1,363 | 1,608 | 0 |
| Data Engineering (`data_engineering/`) | 9 | 312 | 381 | 0 |
| Infrastructure (`infra/`, `k8s/`, `helm/`, `.github/`) | 9 | 202 | 219 | 0 |
| Database & Migrations (`backend/alembic/`) | 3 | 911 | 949 | 0 |
| **Subtotal Production SLOC** | **123** | **9,736** | **11,193** | **0** |
| Testing (`tests/`, `frontend/src/test/`, `frontend/e2e/`) | 18 | 1,660 | 2,039 | 0 |
| Documentation (`*.md`, `docs/*.md`) | 7 | 230 | 275 | 0 |

## Gap to 500,000+ Target
- Current Production SLOC: `9,736 / 500,000` (`1.95%`) — Phases 1–4 complete; continuing multi-session expansion across domain engines, connectors, tests, and UI modules.
