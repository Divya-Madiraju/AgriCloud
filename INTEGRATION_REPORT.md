# Integration Report

| Integration Path | Status | Verification Evidence |
|---|---|---|
| FastAPI ↔ SQLAlchemy 2.0 (45 tables) ↔ Alembic | Verified | Migrations `8a87a53dc1c3` → `f68dac91bdb5` → `4171b84bb45e` applied (`upgrade head`); 45 tables active |
| Auth (JWT + Refresh Rotation + 8-Role RBAC + Tenant Isolation) | Verified | `tests/test_auth_security.py` + `tests/test_security_and_ratelimit.py` + `tests/test_rbac_and_validation_matrix.py` + `tests/test_phase5_management.py` passed |
| Enterprise Portfolio, Multi-Farm Comparison, Crop Profitability & Supply Optimization | Verified | `tests/test_phase5_portfolio.py` + `tests/test_phase5_infra_and_e2e.py` passed |
| Enterprise Org Management, `TenantSubscription` Quotas, Permissions Matrix & Notifications | Verified | `tests/test_phase5_management.py` passed |
| XAI Shapley Attribution, CV Benchmarking & Drift-Gated Retraining | Verified | `tests/test_phase4_xai_mlops.py` + `tests/test_phase4_ml_matrix.py` passed |
| Satellite SAVI/LAI, Historical NDVI Anomalies & Field Comparison | Verified | `tests/test_phase4_satellite.py` passed |
| IoT Batch Telemetry, Anomaly Alerts, Device Status & Auto-Irrigation | Verified | `tests/test_phase4_iot.py` + `tests/test_api_modules_full.py` passed |
| Module 26 Integration Hub (Signed Webhooks + Weather/Market Connectors) | Verified | `tests/test_integrations_hub.py` passed |
| Live Server + Headless Locust Load Test (`uvicorn` + `locust`) | Verified | 11 requests across `/health`, `/api/v1/auth/register`, `/api/v1/crops/recommend` — `0.00%` failure rate |
| React TypeScript Vite Frontend ↔ FastAPI API Types & Proxy | Verified | `tsc -b && vite build` passed (0 errors, 2,243 modules); Vitest 4/4 passed |
| Docker Compose, K8s, Helm, Prometheus & Grafana Configs | Syntax Validated | `docker compose config --quiet` passed; `PyYAML` & JSON tests passed; live container boot blocked because Docker Desktop daemon is offline |
| GitHub Remote / PR Workflow | Pending Auth/Remote | `gh` CLI not installed and no remote configured; 16 local `feature/*` branches merged cleanly |
