# Integration Report

| Integration Path | Status | Verification Evidence |
|---|---|---|
| FastAPI ↔ SQLAlchemy 2.0 (44 tables) ↔ Alembic | Verified | Migrations `8a87a53dc1c3` → `f68dac91bdb5` applied (`upgrade head`); 44 tables active |
| Auth (JWT + Refresh Rotation + 8-Role RBAC + Tenant Isolation) | Verified | `tests/test_auth_security.py` + `tests/test_security_and_ratelimit.py` + `tests/test_rbac_and_validation_matrix.py` + `tests/test_phase4_ml_matrix.py` passed |
| Vertical Slice (Auth → Farmer → Farm → Field GeoJSON → Soil → AI Crop Rec) | Verified | `tests/test_vertical_slice.py` passed |
| XAI Shapley Attribution, CV Benchmarking & Drift-Gated Retraining | Verified | `tests/test_phase4_xai_mlops.py` + `tests/test_phase4_ml_matrix.py` passed |
| Satellite SAVI/LAI, Historical NDVI Anomalies & Field Comparison | Verified | `tests/test_phase4_satellite.py` passed |
| IoT Batch Telemetry, Anomaly Alerts, Device Status & Auto-Irrigation | Verified | `tests/test_phase4_iot.py` + `tests/test_api_modules_full.py` passed |
| PyTorch `LeafDiseaseNet` + Pillow Image Upload (`/api/v1/disease/detect`) | Verified | `tests/test_vertical_slice.py` + `tests/test_ml_pipelines.py` + `tests/test_phase4_ml_matrix.py` passed |
| Module 26 Integration Hub (Signed Webhooks + Weather/Market Connectors) | Verified | `tests/test_integrations_hub.py` passed (3/3) |
| Bulk Soil CSV/JSON, Profiler & Lineage DAG | Verified | `tests/test_data_geo.py` + `tests/test_workers_and_profiler.py` passed |
| React TypeScript Vite Frontend ↔ FastAPI API Types & Proxy | Verified | `tsc -b && vite build` passed (0 errors, 2,242 modules); Vitest 4/4 passed |
| Docker Compose Stack (Postgres+PostGIS, Redis, MinIO, Prometheus, Grafana) | Config Ready | Manifests written in `infra/`; live container runtime boot not yet executed |
| GitHub Remote / PR Workflow | Pending Auth/Remote | `gh` CLI not installed and no remote configured; local branches maintained |
