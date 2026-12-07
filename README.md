# AI-Powered Agriculture Intelligence Cloud (AgriCloud)

An enterprise-grade, multi-tenant intelligent agriculture platform integrating AI/ML, Deep Learning, Computer Vision, IoT telemetry, Geospatial & Satellite Analytics, Data Engineering, and Cloud-Native Infrastructure across the complete agricultural lifecycle.

## Architecture Overview

- **Backend (`backend/`)**: FastAPI, SQLAlchemy 2.0, Alembic, Pydantic v2, JWT + RBAC + multi-tenant isolation, WebSockets, Celery task orchestration, Prometheus metrics.
- **AI/ML (`ml/`)**: Scikit-learn, PyTorch, NumPy, Pandas pipelines for Crop Recommendation, Soil Fertility Classification, Crop Yield Forecasting, Irrigation Optimization, Fertilizer Recommendation, Weather Risk, Market Price Forecasting, Crop Stress/Disease Classification, IoT Predictive Maintenance, and MLOps model registry/drift monitoring.
- **Data Engineering (`data_engineering/`)**: Schema-validated ingestion pipelines (CSV, JSON, IoT telemetry, weather, market, satellite), duplicate detection, quality scoring, data lineage, and catalog.
- **Frontend (`frontend/`)**: React 18, TypeScript, Vite, Tailwind CSS, TanStack Query, Zustand, React Hook Form + Zod, Recharts, Leaflet geospatial mapping.
- **Infrastructure (`infra/`, `k8s/`, `.github/`)**: Docker, Docker Compose, Nginx API gateway, Kubernetes manifests, Helm chart, Prometheus, Grafana, GitHub Actions CI/CD.

## Quick Start (Local Development)

### Backend
```powershell
# Using Python 3.14+
python3 -m uvicorn backend.app.main:app --reload --port 8000
```

### Frontend
```powershell
cd frontend
npm.cmd install
npm.cmd run dev
```

### Tests & LOC Measurement
```powershell
python3 -m pytest tests/ -v
python3 scripts/measure_loc.py
```
