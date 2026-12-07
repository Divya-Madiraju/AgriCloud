# Lines of Code (LOC) Report

> Generated strictly from `scripts/measure_loc.py`. Excludes dependencies (`node_modules`, `.venv`), build outputs (`dist`), caches, generated reports, and duplicate files (`0` skipped).

- **Measurement Timestamp**: 2026-12-07
- **Target Production SLOC**: 500,000+ (multi-session long-horizon roadmap target)
- **Measured Production SLOC**: **15,202**
- **Measured Testing SLOC**: **2,977**
- **Measured Documentation SLOC**: **308**
- **Total Files Counted**: **197**

## Category Breakdown

| Category | Files | SLOC | Raw Lines | Duplicates Skipped |
|---|---:|---:|---:|---:|
| Frontend (`frontend/`) | 27 | 3,324 | 3,551 | 0 |
| Backend (`backend/`) | 66 | 6,640 | 7,833 | 0 |
| AI/ML (`ml/`) | 24 | 2,337 | 2,727 | 0 |
| Data Engineering (`data_engineering/`) | 24 | 1,367 | 1,590 | 0 |
| Infrastructure (`infra/`, `k8s/`, `helm/`, `.github/`) | 14 | 341 | 360 | 0 |
| Database & Migrations (`backend/alembic/`) | 6 | 1,193 | 1,270 | 0 |
| **Subtotal Production SLOC** | **161** | **15,202** | **17,331** | **0** |
| Testing (`tests/`, `frontend/src/test/`, `frontend/e2e/`) | 27 | 2,977 | 3,615 | 0 |
| Documentation (`docs/` & root overview docs) | 9 | 308 | 369 | 0 |

## Gap to 500,000+ Target
- Current Production SLOC: `15,202 / 500,000` (`3.04%`) — Phases 1–7 complete; continuing multi-session expansion across domain engines, connectors, tests, and UI modules.
