# Deployment & Operations Runbook

## 1. Local Development
- **Backend API**: `python3 -m uvicorn backend.app.main:app --reload --port 8000`
- **Database Migrations**: `python3 -m alembic -c backend/alembic.ini upgrade head`
- **Frontend**: `cd frontend && npm.cmd install && npm.cmd run dev`

## 2. Docker Compose Stack
`infra/docker-compose.yml` provisions:
- `postgres` (`postgis/postgis:16-3.4-alpine`)
- `redis` (`redis:7-alpine`)
- `minio` (S3-compatible object storage on ports `9000`/`9001`)
- `backend` (FastAPI on port `8000`)
- `frontend` (Nginx SPA + reverse proxy on port `8080`)
- `prometheus` (port `9090`) & `grafana` (port `3001`)

Start stack:
```bash
cp .env.example .env
docker compose -f infra/docker-compose.yml up --build -d
```

## 3. Kubernetes & Helm
- Manifests: `k8s/deployment.yaml`
- Helm Chart: `helm/Chart.yaml`, `helm/values.yaml`
- CI Pipeline: `.github/workflows/ci.yml`
