# AgriCloud Enterprise Architecture

## 1. System Topology

AgriCloud is organized as a modular, multi-tenant cloud platform separating web presentation, API orchestration, ML training/inference, data engineering, and cloud infrastructure:

- **API Gateway & Reverse Proxy (`infra/nginx.conf`)**: Routes `/api/` and `/ws/` to FastAPI workers and serves the compiled React SPA.
- **Core Application Tier (`backend/app/`)**: FastAPI with Pydantic v2 validation, SQLAlchemy 2.0 ORM, Alembic migrations, JWT + refresh token rotation, 8-role RBAC, token-bucket rate limiting, and Prometheus instrumentation.
- **Domain Modules (01–30)**:
  - Identity, Farmers, Farms, GeoJSON Fields, Crop Cycles
  - Soil Diagnostics, Crop Recommendation, Weather Risk, Disease CV, Pest IPM
  - Smart Irrigation (ET0 + ML), Fertilizer NPK, Satellite NDVI/EVI/NDWI, Geospatial Queries
  - Yield Forecasting, Harvest Planning, Market Prices & Forecasting
  - Supply Chain, Inventory, Orders, Equipment, Finance, Insurance Risk, Government Subsidies
  - AI Assistant (TF-IDF RAG + Live Context), Knowledge Base, IoT Telemetry & WebSocket, Research Workspace, Notifications, Admin Console, MLOps Registry, Data Engineering Catalog
- **AI/ML Subsystem (`ml/`)**: 18 independently testable Scikit-learn and PyTorch models with explicit dataset provenance and evaluation metrics.
- **Data Engineering (`data_engineering/`)**: Tabular ingestion, schema validation, deduplication, imputation, quality scoring, statistical profiling, DAG lineage with cycle rejection, Kafka topic adapter, and Airflow DAG definitions.

## 2. Multi-Tenant Isolation Model

Every tenant-scoped entity includes `tenant_id` indexed at the database level. Authenticated requests derive `tenant_id` solely from the verified JWT subject/user record and filter all SQLAlchemy queries by `Model.tenant_id == current_user.tenant_id`, preventing cross-tenant IDOR.
