# Integration Report

| Integration Path | Status | Verification Evidence |
|---|---|---|
| FastAPI ↔ SQLAlchemy 2.0 (42 tables) ↔ Alembic | Verified | Initial migration `8a87a53dc1c3` generated and applied (`upgrade head`); 42 tables active |
| Auth (JWT + Refresh Rotation + RBAC + Tenant Isolation) | Verified | `tests/test_auth_security.py` passed (3/3) |
| Vertical Slice (Auth → Farmer → Farm → Field GeoJSON → Soil → AI Crop Rec) | Verified | `tests/test_vertical_slice.py` passed |
| PyTorch `LeafDiseaseNet` + Pillow Image Upload (`/api/v1/disease/detect`) | Verified | `tests/test_vertical_slice.py` + `tests/test_ml_pipelines.py` passed |
| Bulk Soil CSV/JSON Data Pipeline (`/api/v1/soil/samples/bulk-upload`) | Verified | `tests/test_vertical_slice.py` + `tests/test_data_geo.py` passed |
| RAG AI Assistant (TF-IDF Knowledge Base + Field Context) | Verified | `tests/test_vertical_slice.py` passed (`field_context_used: True`) |
| MLOps 18-Model Registry & PSI/KS Drift Monitor | Verified | `tests/test_ml_pipelines.py` + `tests/test_vertical_slice.py` passed |
| React TypeScript Vite Frontend ↔ FastAPI API Types & Proxy | Verified (Build + Unit) | `tsc -b && vite build` passed (0 errors); Vitest 3/3 passed |
| Docker Compose Stack (Postgres+PostGIS, Redis, MinIO, Prometheus, Grafana) | Config Ready | Manifests written in `infra/`; live container runtime boot not yet executed |
| GitHub Remote / PR Workflow | Pending Auth/Remote | `gh` CLI not installed and no remote configured; local branches maintained |
