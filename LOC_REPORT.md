# Lines of Code (LOC) Report

> Generated strictly from `scripts/measure_loc.py`. Excludes dependencies (`node_modules`, `.venv`), build outputs (`dist`), caches, generated reports, and duplicate files (`0` skipped).

- **Measurement Timestamp**: 2026-12-07
- **Target Production SLOC**: 500,000+ (multi-session roadmap target)
- **Measured Production SLOC**: **7,623**
- **Measured Testing SLOC**: **547**
- **Measured Documentation SLOC**: **156**
- **Total Files Counted**: **111**

## Category Breakdown

| Category | Files | SLOC | Raw Lines | Duplicates Skipped |
|---|---:|---:|---:|---:|
| Frontend (`frontend/`) | 19 | 1,352 | 1,451 | 0 |
| Backend (`backend/`) | 53 | 3,971 | 4,766 | 0 |
| AI/ML (`ml/`) | 14 | 1,072 | 1,274 | 0 |
| Data Engineering (`data_engineering/`) | 4 | 163 | 201 | 0 |
| Infrastructure (`infra/`, `k8s/`, `helm/`, `.github/`) | 9 | 202 | 218 | 0 |
| Database & Migrations (`backend/alembic/`) | 2 | 863 | 888 | 0 |
| **Subtotal Production SLOC** | **101** | **7,623** | **8,798** | **0** |
| Testing (`tests/`, `frontend/src/test/`) | 7 | 547 | 682 | 0 |
| Documentation (`*.md`) | 3 | 156 | 187 | 0 |

## Gap to 500,000+ Target
- Current Production SLOC: `7,623 / 500,000` (`1.52%`) — Phase 1 vertical slice and 30-module foundation complete; expanding into deeper microservices, domain engines, ETL connectors, UI workspaces, and comprehensive test/docs suites across Phase 2+.
