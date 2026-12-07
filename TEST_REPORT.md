# Automated Test & Performance Report

> Only verified executions run directly in this session are reported below.

## Summary

| Suite | Command | Passed | Failed | Coverage / Benchmark | Notes |
|---|---|---:|---:|---|---|
| Backend, Security, DB, Workers, ML, Vision & Infra (`pytest`) | `python3.exe -m pytest tests/ -v --cov=backend --cov=ml --cov=data_engineering --cov-report=term-missing` | **142** | 0 | **96%** (6,116 stmts, 265 missed) | `locust` plugin disabled via `pytest.ini`; executed outside network sandbox for Windows asyncio socketpair |
| Frontend Build (`tsc -b && vite build`) | `npm.cmd --prefix frontend run build` | Build OK | 0 | 0 TS errors | Built 2,244 modules into `frontend/dist` |
| Frontend Unit (`vitest`) | `npm.cmd --prefix frontend run test` | **4** | 0 | Not measured | `src/test/App.test.tsx` (Landing, Auth validation, all 11 dashboard tabs incl. Security/Health Console, Dark mode, Logout) |
| Live Server + Locust Load Test (`locust`) | `locust -f tests/performance/locustfile.py --headless -u 8 -r 4 -t 6s --host http://127.0.0.1:8012 --only-summary` | **26 reqs** | **0 (0.00%)** | `GET /health` med `5ms`, `/health/ready` `9ms`, cached `/enterprise/portfolio` med `13ms`, `POST /crops/recommend` med `93ms` | Executed against live Phase 8 `uvicorn` on port `8012` |
| Before/After DB, Kafka & ML Benchmarks (`bench_phase8.py`) | `bench_phase8.py` across 30 fields / 500 stream msgs / 100 ML pairs | Verified | 0 | DB compare: **91 queries (95.75ms) -> 6 queries (11.80ms)**; Kafka 500-msg: **180.3 msgs/s**; Dual ML: **92.76ms/pair** | Measured directly on local SQLite WAL & PartitionedStreamBroker |
| Docker Compose Config Validation (Core, Kafka, Airflow) | `docker compose -f ... config --quiet` | **Valid (3/3)** | 0 | — | YAML & healthcheck schemas validated; live container boot blocked because Docker Desktop daemon is offline |
| Playwright E2E Spec (`frontend/e2e/agricloud.spec.ts`) | Config ready | Spec ready | — | — | Not executed live yet; requires `@playwright/test` + Chromium browser install |

## Verified Test Count: **146 Passed, 0 Failed** (142 `pytest` + 4 `vitest`)

## Gap to Engineering Targets
- Target: 500+ automated tests (currently **146** verified passing tests across backend/security/ML/data-eng/frontend; expanding in Phase 9+).
- Live Playwright E2E browser run and full multi-container Docker Compose runtime boot pending Docker Desktop daemon startup & Playwright browser installation.
