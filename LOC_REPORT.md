# Lines of Code (LOC) Report

> Generated strictly from `scripts/measure_loc.py`. Excludes dependencies (`node_modules`, `.venv`), build outputs (`dist`), caches, generated reports, and duplicate files (`0` skipped).

- **Measurement Timestamp**: 2026-12-07
- **Target Production SLOC**: 500,000+ (multi-session long-horizon roadmap target)
- **Measured Production SLOC**: **13,106**
- **Measured Testing SLOC**: **2,446**
- **Measured Documentation SLOC**: **286**
- **Total Files Counted**: **184**

## Category Breakdown

| Category | Files | SLOC | Raw Lines | Duplicates Skipped |
|---|---:|---:|---:|---:|
| Frontend (`frontend/`) | 27 | 2,895 | 3,103 | 0 |
| Backend (`backend/`) | 65 | 6,007 | 7,126 | 0 |
| AI/ML (`ml/`) | 17 | 1,363 | 1,608 | 0 |
| Data Engineering (`data_engineering/`) | 24 | 1,367 | 1,590 | 0 |
| Infrastructure (`infra/`, `k8s/`, `helm/`, `.github/`) | 14 | 341 | 360 | 0 |
| Database & Migrations (`backend/alembic/`) | 5 | 1,133 | 1,197 | 0 |
| **Subtotal Production SLOC** | **152** | **13,106** | **14,984** | **0** |
| Testing (`tests/`, `frontend/src/test/`, `frontend/e2e/`) | 24 | 2,446 | 2,985 | 0 |
| Documentation (`docs/` & root overview docs) | 8 | 286 | 342 | 0 |

## Gap to 500,000+ Target
- Current Production SLOC: `13,106 / 500,000` (`2.62%`) — Phases 1–6 complete; continuing multi-session expansion across domain engines, connectors, tests, and UI modules.
