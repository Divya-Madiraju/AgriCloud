# Automated Test Report

> Only verified test executions run directly after the latest code edits are reported below.

## Summary

| Suite | Command | Passed | Failed | Coverage / Build | Notes |
|---|---|---:|---:|---|---|
| Backend, ML, Workers & Data (`pytest`) | `python3 -m pytest tests/ -v --cov=backend --cov=ml --cov=data_engineering --cov-report=term-missing` | **26** | 0 | **97%** (3,173 stmts, 87 missed) | `locust` plugin disabled via `pytest.ini`; executed outside network sandbox for Windows asyncio socketpair |
| Frontend Build (`tsc -b && vite build`) | `npm.cmd --prefix frontend run build` | Build OK | 0 | 0 TS errors | Built 2,240 modules into `frontend/dist` |
| Frontend Unit (`vitest`) | `npm.cmd --prefix frontend run test` | **3** | 0 | Not measured | `src/test/App.test.tsx` covering Landing, Auth, Overview, Supply/Equip, Research/Admin, MLOps & Dark mode |

## Verified Test Cases (29 Total Passed, 0 Failed)
- `tests/test_api_modules_full.py` (4 tests): auth API keys/logout/role update, farmers/farms/fields/crop cycles, supply chain/equipment/market/finance/subsidies, knowledge/research/iot/data-catalog/metrics/WebSocket.
- `tests/test_auth_security.py` (3 tests): health + security headers, refresh rotation + token family reuse revocation, multi-tenant isolation & RBAC.
- `tests/test_data_geo.py` (3 tests): bulk soil CSV/JSON ingestion + dedup/imputation, GeoJSON polygon validation + geodesic area/centroid/haversine.
- `tests/test_ml_hypothesis.py` (4 tests): Hypothesis property tests for NDVI/EVI/NDWI bounds, ET0 positivity, profitability break-even identity, fertilizer & drift edge cases.
- `tests/test_ml_pipelines.py` (5 tests): all 18 ML/PyTorch models, registry, and PSI/KS drift checks.
- `tests/test_security_and_ratelimit.py` (3 tests): bcrypt long-password normalization, filename sanitization, sliding-window rate limiter, cross-tenant resource isolation, invalid upload rejection.
- `tests/test_vertical_slice.py` (1 test): full end-to-end agricultural lifecycle across all 30 modules.
- `tests/test_workers_and_profiler.py` (3 tests): dataset profiler, DAG lineage cycle rejection, background worker retries, and Markdown/CSV report exports.
- `frontend/src/test/App.test.tsx` (3 tests): landing CTA, auth mode toggle, multi-tab dashboard + dark mode toggle.

## Gap to Engineering Targets
- Target: 500+ automated tests (currently 29 verified tests across backend/ML/frontend; expanding in Phase 3+).
- Playwright E2E browser suite and Locust live load test pending running container stack benchmark.
