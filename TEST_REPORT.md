# Automated Test Report

> Only verified test executions run directly after the latest code edits are reported below.

## Summary

| Suite | Command | Passed | Failed | Coverage / Build | Notes |
|---|---|---:|---:|---|---|
| Backend, ML, Satellite, IoT & Data (`pytest`) | `python3 -m pytest tests/ -v --cov=backend --cov=ml --cov=data_engineering --cov-report=term-missing` | **94** | 0 | **97%** (3,645 stmts, 96 missed) | `locust` plugin disabled via `pytest.ini`; executed outside network sandbox for Windows asyncio socketpair |
| Frontend Build (`tsc -b && vite build`) | `npm.cmd --prefix frontend run build` | Build OK | 0 | 0 TS errors | Built 2,242 modules into `frontend/dist` |
| Frontend Unit (`vitest`) | `npm.cmd --prefix frontend run test` | **4** | 0 | Not measured | `src/test/App.test.tsx` (Landing, Auth validation, all 9 dashboard tabs, Satellite/IoT/XAI views, Dark mode, Logout) |
| Playwright E2E Spec (`frontend/e2e/agricloud.spec.ts`) | Config ready | Spec ready | — | — | Requires live dev servers + `@playwright/test` browser binary installation |

## Verified Test Suites (98 Total Passed, 0 Failed)
- `tests/test_api_modules_full.py` (4 tests)
- `tests/test_auth_security.py` (3 tests)
- `tests/test_data_geo.py` (3 tests)
- `tests/test_integrations_hub.py` (3 tests)
- `tests/test_ml_hypothesis.py` (4 tests)
- `tests/test_ml_pipelines.py` (5 tests)
- `tests/test_phase4_iot.py` (1 test)
- `tests/test_phase4_ml_matrix.py` (34 parameterized & RBAC/retrain tests)
- `tests/test_phase4_satellite.py` (1 test)
- `tests/test_phase4_xai_mlops.py` (2 tests)
- `tests/test_rbac_and_validation_matrix.py` (22 parameterized tests)
- `tests/test_security_and_ratelimit.py` (3 tests)
- `tests/test_vertical_slice.py` (1 test)
- `tests/test_workers_and_profiler.py` (3 tests)
- `frontend/src/test/App.test.tsx` (4 Vitest component tests)

## Gap to Engineering Targets
- Target: 500+ automated tests (currently **98** verified passing tests across backend/ML/frontend; expanding in Phase 5+).
- Live Playwright E2E browser execution and Locust load test pending live multi-container stack boot.
