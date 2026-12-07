# Lines of Code (LOC) Report

> Generated strictly from `scripts/measure_loc.py`. Excludes dependencies (`node_modules`, `.venv`), build outputs (`dist`), caches, generated reports, and duplicate files (`0` skipped).

- **Measurement Timestamp**: 2026-12-07
- **Target Production SLOC**: 500,000+ (multi-session long-horizon roadmap target)
- **Measured Production SLOC**: **16,387**
- **Measured Testing SLOC**: **3,417**
- **Measured Documentation SLOC**: **340**
- **Total Files Counted**: **209**

## Category Breakdown

| Category | Files | SLOC | Raw Lines | Duplicates Skipped |
|---|---:|---:|---:|---:|
| Frontend (`frontend/`) | 27 | 3,407 | 3,637 | 0 |
| Backend (`backend/`) | 70 | 7,583 | 8,920 | 0 |
| AI/ML (`ml/`) | 24 | 2,337 | 2,727 | 0 |
| Data Engineering (`data_engineering/`) | 24 | 1,388 | 1,617 | 0 |
| Infrastructure (`infra/`, `k8s/`, `helm/`, `.github/`) | 16 | 457 | 476 | 0 |
| Database & Migrations (`backend/alembic/`) | 7 | 1,215 | 1,305 | 0 |
| **Subtotal Production SLOC** | **168** | **16,387** | **18,682** | **0** |
| Testing (`tests/`, `frontend/src/test/`, `frontend/e2e/`) | 30 | 3,417 | 4,157 | 0 |
| Documentation (`docs/` & root overview docs) | 11 | 340 | 410 | 0 |

## Gap to 500,000+ Target
- Current Production SLOC: `16,387 / 500,000` (`3.28%`) — Phases 1–8 complete; continuing multi-session expansion across domain engines, connectors, tests, and UI modules.
