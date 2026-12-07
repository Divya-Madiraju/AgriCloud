# Automated Test Report

> Only verified test executions run directly in this session are reported below.

## Summary

| Suite | Command | Passed | Failed | Coverage / Build | Notes |
|---|---|---:|---:|---|---|
| Backend, ML & Data (`pytest`) | `python3 -m pytest tests/ -p no:locust -v --cov=backend --cov=ml --cov=data_engineering --cov-report=term-missing` | 12 | 0 | **90%** (2,975 stmts, 293 missed) | `locust` plugin disabled via `pytest.ini` due to gevent conflict on Python 3.14; executed outside network sandbox for Windows asyncio socketpair |
| Frontend Build (`tsc -b && vite build`) | `npm.cmd --prefix frontend run build` | Build OK | 0 | 0 TS errors | Built 2,237 modules into `frontend/dist` |
| Frontend Unit (`vitest`) | `npm.cmd --prefix frontend run test` | 3 | 0 | Not measured | `src/test/App.test.tsx` |

## Verified Test Cases (15 Total Passed, 0 Failed)
- `tests/test_auth_security.py`: health + security headers, register/login/refresh rotation + token family reuse revocation, multi-tenant isolation & RBAC matrix.
- `tests/test_data_geo.py`: soil CSV/JSON ingestion with deduplication, imputation & quality scoring; GeoJSON polygon validation, geodesic area, centroid, and haversine distance.
- `tests/test_ml_pipelines.py`: Crop Recommendation, Soil Fertility & Suitability, PyTorch `LeafDiseaseNet`, Pest ID, Yield Forecasting, Weather Risk, Irrigation ET0, Fertilizer NPK, Market Forecasting, Profitability, Vegetation Indices, Satellite Classification, IoT Anomaly Detection, and 18-Model Registry + PSI/KS Drift Detection.
- `tests/test_vertical_slice.py`: Full end-to-end HTTP lifecycle across all 30 modules.
- `frontend/src/test/App.test.tsx`: Landing page CTA, Register/Sign In mode toggle, authenticated multi-tab dashboard & MLOps view switch.

## Gap to Engineering Targets
- Target: 500+ automated tests (currently 15 verified tests across backend/ML/frontend; expanding in Phase 2).
- Playwright E2E browser suite and Locust load execution pending live server benchmark phase.
