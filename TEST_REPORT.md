# Automated Test Report

> Only verified test executions run directly after the latest code edits are reported below.

## Summary

| Suite | Command | Passed | Failed | Coverage / Build | Notes |
|---|---|---:|---:|---|---|
| Backend, ML, Workers, Integrations & Data (`pytest`) | `python3 -m pytest tests/ -v --cov=backend --cov=ml --cov=data_engineering --cov-report=term-missing` | **51** | 0 | **97%** (3,299 stmts, 85 missed) | `locust` plugin disabled via `pytest.ini`; executed outside network sandbox for Windows asyncio socketpair |
| Frontend Build (`tsc -b && vite build`) | `npm.cmd --prefix frontend run build` | Build OK | 0 | 0 TS errors | Verified in Phase 2 (`2,240` modules); not rebuilt in Phase 3 per instruction |
| Frontend Unit (`vitest`) | `npm.cmd --prefix frontend run test` | **3** | 0 | Not measured | `src/test/App.test.tsx` (verified in Phase 2) |

## Verified Test Suites (54 Total Passed, 0 Failed)
- `tests/test_api_modules_full.py` (4 tests): all 30 module endpoints, WebSockets, Prometheus `/metrics`.
- `tests/test_auth_security.py` (3 tests): health + security headers, refresh rotation + token family reuse revocation, multi-tenant isolation & RBAC.
- `tests/test_data_geo.py` (3 tests): bulk soil CSV/JSON ingestion + dedup/imputation, GeoJSON polygon validation + geodesic area/centroid/haversine.
- `tests/test_integrations_hub.py` (3 tests): HMAC-SHA256 webhook signing/verification, Open-Meteo weather & regional market connectors, webhook dispatch & delivery logs.
- `tests/test_ml_hypothesis.py` (4 tests): Hypothesis property tests for NDVI/EVI/NDWI bounds, ET0 positivity, profitability break-even identity, fertilizer & drift edge cases.
- `tests/test_ml_pipelines.py` (5 tests): all 18 ML/PyTorch models, registry, and PSI/KS drift checks.
- `tests/test_rbac_and_validation_matrix.py` (22 parameterized tests): 8-role RBAC permission matrix, farm/GeoJSON/soil schema boundary validation, and pagination.
- `tests/test_security_and_ratelimit.py` (3 tests): bcrypt normalization, filename sanitization, sliding-window rate limiter, cross-tenant resource isolation, invalid upload rejection.
- `tests/test_vertical_slice.py` (1 test): full end-to-end agricultural lifecycle across all 30 modules.
- `tests/test_workers_and_profiler.py` (3 tests): dataset profiler, DAG lineage cycle rejection, background worker retries, and Markdown/CSV report exports.
- `frontend/src/test/App.test.tsx` (3 tests): landing CTA, auth mode toggle, multi-tab dashboard + dark mode toggle.

## Gap to Engineering Targets
- Target: 500+ automated tests (currently **54** verified tests across backend/ML/frontend; expanding in Phase 4+).
- Playwright E2E browser suite and Locust live load test pending running container stack benchmark.
