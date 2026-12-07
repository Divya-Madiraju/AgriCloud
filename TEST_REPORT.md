# Automated Test & Performance Report

> Only verified executions run directly in this session are reported below.

## Summary

| Suite | Command | Passed | Failed | Coverage / Build | Notes |
|---|---|---:|---:|---|---|
| Backend, ML, Satellite, IoT, Enterprise & Infra (`pytest`) | `python3 -m pytest tests/ -v --cov=backend --cov=ml --cov=data_engineering --cov-report=term-missing` | **110** | 0 | **97%** (3,900 stmts, 102 missed) | `locust` plugin disabled via `pytest.ini`; executed outside network sandbox for Windows asyncio socketpair |
| Frontend Build (`tsc -b && vite build`) | `npm.cmd --prefix frontend run build` | Build OK | 0 | 0 TS errors | Built 2,243 modules into `frontend/dist` |
| Frontend Unit (`vitest`) | `npm.cmd --prefix frontend run test` | **4** | 0 | Not measured | `src/test/App.test.tsx` (Landing, Auth validation, all 10 dashboard tabs incl. Enterprise Portfolio, Dark mode, Logout) |
| Live Server + Locust Performance Test (`locust`) | `locust -f tests/performance/locustfile.py --headless -u 5 -r 2 -t 6s --host http://127.0.0.1:8011 --only-summary` | **11 reqs** | **0 (0.00%)** | Avg 482ms, Med 530ms (`GET /health` med 7ms, `POST /crops/recommend` med 68ms) | Executed against live `uvicorn` on port `8011` |
| Docker Compose Config Validation | `docker compose -f infra/docker-compose.yml config --quiet` | **Valid** | 0 | — | YAML & env schema validated; live container boot blocked because Docker Desktop daemon is not running |
| Playwright E2E Spec (`frontend/e2e/agricloud.spec.ts`) | Config ready | Spec ready | — | — | Not executed live yet; requires `@playwright/test` + Chromium browser install |

## Verified Test Count: **114 Passed, 0 Failed** (110 `pytest` + 4 `vitest`)

## Gap to Engineering Targets
- Target: 500+ automated tests (currently **114** verified passing tests across backend/ML/frontend; expanding in Phase 6+).
- Live Playwright E2E browser run and full multi-container Docker Compose boot pending Docker Desktop daemon startup & Playwright browser installation.
