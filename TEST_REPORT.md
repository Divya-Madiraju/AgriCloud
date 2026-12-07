# Automated Test & Performance Report

> Only verified executions run directly in this session are reported below.

## Summary

| Suite | Command | Passed | Failed | Coverage / Build | Notes |
|---|---|---:|---:|---|---|
| Backend, ML, Vision, Multimodal, RAG, Data Eng & Infra (`pytest`) | `python3.exe -m pytest tests/ -v --cov=backend --cov=ml --cov=data_engineering --cov-report=term-missing` | **132** | 0 | **96%** (5,467 stmts, 202 missed) | `locust` plugin disabled via `pytest.ini`; executed outside network sandbox for Windows asyncio socketpair |
| Frontend Build (`tsc -b && vite build`) | `npm.cmd --prefix frontend run build` | Build OK | 0 | 0 TS errors | Built 2,244 modules into `frontend/dist` |
| Frontend Unit (`vitest`) | `npm.cmd --prefix frontend run test` | **4** | 0 | Not measured | `src/test/App.test.tsx` (Landing, Auth validation, all 11 dashboard tabs incl. Multimodal/Vision/Experiment Studio & Lakehouse, Dark mode, Logout) |
| Live Server + Locust Performance Test (`locust`, Phase 5 baseline) | `locust -f tests/performance/locustfile.py --headless -u 5 -r 2 -t 6s --host http://127.0.0.1:8011 --only-summary` | **11 reqs** | **0 (0.00%)** | Avg 482ms, Med 530ms (`GET /health` med 7ms, `POST /crops/recommend` med 68ms) | Executed against live `uvicorn` on port `8011` |
| Docker Compose Config Validation (Core, Kafka, Airflow) | `docker compose -f infra/docker-compose.yml config --quiet`, `docker compose -f infra/kafka/docker-compose.kafka.yml config --quiet`, `docker compose -f infra/airflow/docker-compose.airflow.yml config --quiet` | **Valid (3/3)** | 0 | — | YAML & env schemas validated; live container boot blocked because Docker Desktop daemon is not running |
| Playwright E2E Spec (`frontend/e2e/agricloud.spec.ts`) | Config ready | Spec ready | — | — | Not executed live yet; requires `@playwright/test` + Chromium browser install |

## Verified Test Count: **136 Passed, 0 Failed** (132 `pytest` + 4 `vitest`)

## Gap to Engineering Targets
- Target: 500+ automated tests (currently **136** verified passing tests across backend/ML/vision/data-eng/frontend; expanding in Phase 8+).
- Live Playwright E2E browser run and full multi-container Docker Compose + Kafka + Airflow runtime boot pending Docker Desktop daemon startup & Playwright browser installation.
