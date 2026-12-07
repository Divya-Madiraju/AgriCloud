# Integration Report

| Integration Path | Status | Verification Evidence |
|---|---|---|
| FastAPI ↔ SQLAlchemy 2.0 (44 tables) ↔ Alembic | Verified | Migrations `8a87a53dc1c3` → `f68dac91bdb5` applied (`upgrade head`); 44 tables active |
| Auth (JWT + Refresh Rotation + 8-Role RBAC + Tenant Isolation) | Verified | `tests/test_auth_security.py` + `tests/test_security_and_ratelimit.py` + `tests/test_rbac_and_validation_matrix.py` passed |
| Vertical Slice (Auth → Farmer → Farm → Field GeoJSON → Soil → AI Crop Rec) | Verified | `tests/test_vertical_slice.py` passed |
| PyTorch `LeafDiseaseNet` + Pillow Image Upload (`/api/v1/disease/detect`) | Verified | `tests/test_vertical_slice.py` + `tests/test_ml_pipelines.py` + `tests/test_security_and_ratelimit.py` passed |
| Module 26 Integration Hub (Signed Webhooks + Weather/Market Connectors) | Verified | `tests/test_integrations_hub.py` passed (3/3) |
| Bulk Soil CSV/JSON, Profiler & Lineage DAG (`/api/v1/soil/*`, `/api/v1/data-engineering/*`) | Verified | `tests/test_data_geo.py` + `tests/test_workers_and_profiler.py` passed |
| Background Workers & Exportable Reports (`/api/v1/workers/*`, `/api/v1/reports/*`) | Verified | `tests/test_workers_and_profiler.py` passed |
| WebSocket Real-Time IoT Telemetry (`/ws/telemetry`) & Prometheus (`/metrics`) | Verified | `tests/test_api_modules_full.py` passed |
| RAG AI Assistant (TF-IDF Knowledge Base + Field Context) | Verified | `tests/test_vertical_slice.py` passed (`field_context_used: True`) |
| MLOps 18-Model Registry & PSI/KS Drift Monitor | Verified | `tests/test_ml_pipelines.py` + `tests/test_vertical_slice.py` passed |
| React TypeScript Vite Frontend ↔ FastAPI API Types & Proxy | Verified (Phase 2) | `tsc -b && vite build` passed (0 errors, 2,240 modules); Vitest 3/3 passed |
| Docker Compose Stack (Postgres+PostGIS, Redis, MinIO, Prometheus, Grafana) | Config Ready | Manifests written in `infra/`; live container runtime boot not yet executed |
| GitHub Remote / PR Workflow | Pending Auth/Remote | `gh` CLI not installed and no remote configured; local branches maintained |
