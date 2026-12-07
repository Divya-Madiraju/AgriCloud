# Development Roadmap — AI-Powered Agriculture Intelligence Cloud

## Engineering Targets & Governance

| Target | Goal | Counting & Verification Rules |
|---|---|---|
| Production SLOC | 500,000+ SLOC | Measured via `scripts/measure_loc.py`, excluding deps, builds, caches, generated reports, duplicates |
| Meaningful Commits | 100+ (preferred 200+) | Verified via `git rev-list --count HEAD` |
| GitHub PRs | 100+ (preferred 120–150) | Only verified GitHub PRs counted; local `feature/*` branches prepared when GitHub auth/remote is unavailable |
| Automated Tests | 500+ tests, 80%+ coverage | Verified via `pytest` and `vitest` actual runs |
| Modules | 30 interconnected modules | Full backend, DB, API, UI, docs, tests |
| AI/ML Models | 18 testable models | Real/public/synthetic datasets explicitly labeled; real computed metrics only |

## Workstreams (A – Y) & 105 Planned PR Deliverables

### Workstream A: Architecture & Foundation
- **PR-001** (`feature/arch-foundation`): Monorepo architecture, LOC counter, Git workflow, roadmap & trackers
- **PR-002** (`feature/config-logging`): Centralized settings, structured JSON logging, OpenTelemetry/request-ID middleware
- **PR-003** (`feature/db-core`): Async/sync SQLAlchemy engine, multi-tenant base models, Alembic migrations setup
- **PR-004** (`feature/api-gateway-core`): Health checks, API v1 versioning, pagination, filtering, rate limiting, error handlers

### Workstream B: Identity & User Management (Module 01, 02)
- **PR-005** (`feature/iam-auth`): User registration, bcrypt/argon2 password hashing, JWT access + refresh token rotation
- **PR-006** (`feature/iam-rbac`): Role-based access control (`farmer`, `agronomist`, `researcher`, `supplier`, `admin`, `gov_official`, `analyst`), tenant isolation
- **PR-007** (`feature/farmer-profiles`): Farmer management profiles, regional metadata, onboarding workflows
- **PR-008** (`feature/audit-logging`): Immutable security & data-access audit log service

### Workstream C: Farm & Field Management (Module 03)
- **PR-009** (`feature/farm-crud`): Multi-tenant Farm CRUD, ownership, climate zone & region assignment
- **PR-010** (`feature/field-geospatial`): Field registration, polygon boundary GeoJSON validation, area/centroid computation
- **PR-011** (`feature/crop-cycles`): Crop cycle lifecycle management (planting, vegetative, flowering, harvest)

### Workstream D: Soil Intelligence (Module 04)
- **PR-012** (`feature/soil-models`): Soil sample schema (N, P, K, pH, EC, organic carbon, moisture, texture)
- **PR-013** (`feature/soil-ingestion`): Bulk CSV/JSON soil lab upload, validation, duplicate detection
- **PR-014** (`feature/soil-ml`): Model 02 (Soil Fertility Classification) & Model 03 (Soil Suitability Prediction)

### Workstream E: Crop Recommendation (Module 05)
- **PR-015** (`feature/crop-catalog`): Multi-region crop agronomy database & optimal growing envelopes
- **PR-016** (`feature/crop-ml`): Model 01 (Crop Recommendation) training, evaluation, SHAP/feature-importance explainability
- **PR-017** (`feature/crop-api-ui`): End-to-end Crop Recommendation API + Frontend interactive advisor

### Workstream F: Weather Intelligence (Module 06)
- **PR-018** (`feature/weather-ingestion`): Configurable weather provider client + historical observation store
- **PR-019** (`feature/weather-risk-ml`): Model 07 (Weather Risk Prediction: frost, drought, heatwave, flood indices)
- **PR-020** (`feature/weather-alerts`): Hyperlocal weather alerts & forecast dashboard widgets

### Workstream G: Disease & Pest Intelligence (Modules 07, 08)
- **PR-021** (`feature/disease-detection-cv`): Model 04 (Crop Disease Detection CNN/feature extractor + secure image upload)
- **PR-022** (`feature/pest-intelligence`): Model 05 (Pest Identification) + pest outbreak tracking & IPM recommendations
- **PR-023** (`feature/disease-pest-ui`): Disease scanner & pest risk map frontend

### Workstream H: Irrigation & Fertilizer Intelligence (Modules 09, 10)
- **PR-024** (`feature/irrigation-engine`): Evapotranspiration (ET0 Penman-Monteith) + Model 09 (Irrigation Optimization)
- **PR-025** (`feature/irrigation-schedules`): Automated irrigation scheduling & water budget analytics
- **PR-026** (`feature/fertilizer-ml`): Model 10 (Fertilizer NPK Recommendation) & nutrient balance planner

### Workstream I: Crop Growth, Satellite & Geospatial (Modules 11, 12, 13)
- **PR-027** (`feature/vegetation-indices`): NDVI, EVI, NDWI, SAVI computation & Model 13 (Vegetation Index Analysis)
- **PR-028** (`feature/satellite-pipeline`): Model 12 (Satellite Land/Crop Classification) & scene catalog
- **PR-029** (`feature/crop-growth-stress`): Model 11 (Crop Stress Detection) & phenology tracking
- **PR-030** (`feature/geospatial-queries`): PostGIS-compatible spatial queries, field comparison, historical map layers

### Workstream J: Yield Forecasting & Harvest Planning (Modules 14, 15)
- **PR-031** (`feature/yield-forecasting-ml`): Model 06 (Crop Yield Forecasting) with confidence intervals
- **PR-032** (`feature/harvest-estimation-ml`): Model 16 (Harvest Time Estimation) & maturity windows
- **PR-033** (`feature/harvest-planning`): Harvest logistics, crew/equipment allocation & yield reconciliation

### Workstream K: Market Intelligence (Module 16)
- **PR-034** (`feature/market-prices`): Regional commodity market price ingestion & historical ledger
- **PR-035** (`feature/price-forecasting-ml`): Model 08 (Market Price Forecasting) & Model 17 (Demand Forecasting)
- **PR-036** (`feature/market-ui`): Commodity price trends, arbitrage & sell-window advisor UI

### Workstream L: Supply Chain & Equipment (Modules 17, 28)
- **PR-037** (`feature/suppliers-inventory`): Supplier directory, seed/fertilizer/input inventory management
- **PR-038** (`feature/orders-fulfillment`): Order workflow, cold-chain tracking, delivery milestones
- **PR-039** (`feature/equipment-resources`): Farm machinery, maintenance logs, utilization tracking

### Workstream M: Agricultural Finance & Insurance & Subsidies (Modules 18, 29, 30)
- **PR-040** (`feature/finance-ledger`): Farm income/expense ledger, cost-per-hectare & ROI analytics
- **PR-041** (`feature/profitability-ml`): Model 18 (Farm Profitability Prediction) & cashflow scenarios
- **PR-042** (`feature/insurance-risk`): Crop insurance risk scoring, claim evidence packages
- **PR-043** (`feature/subsidies-schemes`): Government scheme & subsidy eligibility matching engine

### Workstream N: AI Agricultural Assistant & Knowledge (Modules 19, 27)
- **PR-044** (`feature/knowledge-base`): Multilingual agricultural knowledge repository & crop playbooks
- **PR-045** (`feature/rag-indexing`): Hybrid TF-IDF/vector agronomic document retrieval engine
- **PR-046** (`feature/ai-assistant`): Context-aware AI Agronomist chat (grounded in farm, soil, weather, and KB context)

### Workstream O: IoT Device Management & Telemetry (Module 23)
- **PR-047** (`feature/iot-registry`): IoT gateway/sensor registry, provisioning tokens, health heartbeats
- **PR-048** (`feature/iot-telemetry-ws`): Real-time WebSocket & batch telemetry ingestion + anomaly detection (Model 14)
- **PR-049** (`feature/iot-predictive-maint`): Model 15 (IoT Predictive Maintenance) & sensor drift alerts

### Workstream P: Data Engineering Platform (Module 26 / Part 6)
- **PR-050** (`feature/data-validation`): Unified schema validator, missing value handler, quality scoring
- **PR-051** (`feature/data-lineage`): Dataset versioning, data catalog, lineage graph tracking
- **PR-052** (`feature/etl-pipelines`): Reusable batch & streaming ETL connectors, Airflow DAGs, Kafka consumer/producer adapters
- **PR-053** (`feature/integration-hub`): External webhooks, API keys, and partner integration hub

### Workstream Q: Research Workspace & Analytics (Modules 21, 22)
- **PR-054** (`feature/research-experiments`): Agronomic A/B trial design, hypothesis tracking, statistical analysis
- **PR-055** (`feature/analytics-reports`): Exportable PDF/CSV/JSON farm & regional intelligence reports

### Workstream R: Administration, Notifications & Console (Modules 20, 24)
- **PR-056** (`feature/notifications-center`): Multi-channel notification & alert rules engine + WebSocket push
- **PR-057** (`feature/admin-console`): Tenant management, role assignment, system diagnostics, feature flags

### Workstream S: MLOps Platform (Module 25)
- **PR-058** (`feature/ml-registry`): Model registry, artifact versioning, metadata & dataset provenance
- **PR-059** (`feature/ml-monitoring-drift`): PSI/KS data drift detection, accuracy tracking, automated retraining triggers

### Workstream T: Frontend Enterprise SaaS (Part 8)
- **PR-060** (`feature/fe-design-system`): Vite + React + TS + Tailwind theme, dark/light mode, accessible UI primitives
- **PR-061** (`feature/fe-landing-auth`): Public landing page, login/register, role switcher/RBAC route guards
- **PR-062** (`feature/fe-role-dashboards`): Role-specific dashboards (Farmer, Agronomist, Researcher, Supplier, Business, Admin)
- **PR-063** (`feature/fe-farms-geo-map`): Interactive Leaflet farm/field polygon map, NDVI layer overlays
- **PR-064** (`feature/fe-soil-crop-advisor`): Soil lab analyzer & AI Crop Recommendation interactive workspace
- **PR-065** (`feature/fe-weather-disease-pest`): Weather intelligence, disease image diagnostic, pest tracker views
- **PR-066** (`feature/fe-irrigation-fertilizer`): Irrigation scheduler & fertilizer planner views
- **PR-067** (`feature/fe-yield-market-supply`): Yield forecast, market price charts, supply chain & equipment views
- **PR-068** (`feature/fe-finance-iot-ai`): Finance ROI, IoT live telemetry console, AI Assistant chat, Research & MLOps views

### Workstream U–Y: Security, Testing, DevOps, Performance, Documentation & Audit
- **PR-069 – PR-078**: Security hardening (CSRF, headers, upload sanitizer, dependency audit, secret scanning, RBAC matrix tests)
- **PR-079 – PR-088**: Comprehensive backend unit/integration/ML tests, frontend Vitest suites, Playwright E2E specs
- **PR-089 – PR-096**: Dockerfiles, Docker Compose (Postgres+PostGIS, Redis, MinIO, Kafka, MLflow, Prometheus, Grafana), Kubernetes & Helm charts, GitHub Actions CI/CD
- **PR-097 – PR-101**: Locust load tests, query optimization, caching, DB indexing benchmarks
- **PR-102 – PR-105**: Architecture docs, OpenAPI specs, operator runbooks, final engineering audit

---

## Checkpoint Status Through Phase 4
- **Phase 1–3**: Core 30-module FastAPI backend, 44-table Alembic DB, 18 ML models, Data Profiler/Lineage, Integration Hub Webhooks & Connectors, React SaaS UI, Docker/K8s/Helm/CI.
- **Phase 4 (Completed)**:
  - XAI Shapley-style local attribution & counterfactual sensitivity (`ml/mlops/explainability.py`)
  - 4-fold CV Multi-Algorithm Model Benchmarking (`ml/mlops/benchmarking.py`)
  - Drift-gated retraining & DB model versioning (`ml/mlops/retraining.py`)
  - Satellite SAVI/LAI indices, historical NDVI Z-score anomaly detection, multi-scene batch ingest & cross-field comparison (`backend/app/services/satellite_service.py`)
  - IoT batch telemetry alerts, device status updates & live auto-irrigation summary (`backend/app/services/iot_service.py`)
  - React SaaS `SatelliteAnalyticsView`, `IoTMonitoringView`, `PlatformAIView` XAI/benchmark/retrain panels + Playwright E2E spec (`frontend/e2e/agricloud.spec.ts`)
- **Phase 5 (Completed)**:
  - Enterprise Farm Portfolio Analytics, Multi-Farm Performance Comparison, Crop Profitability Forecasting, Supply Chain Reorder Optimization, Regional Weather-Risk Analytics & Predictive Reporting (`backend/app/services/portfolio_service.py`, `backend/app/api/v1/enterprise_analytics.py`)
  - Multi-Tenant Organization Management, `TenantSubscription` Quota Tracking (Alembic `4171b84bb45e`, 45 total tables), RBAC Permissions Matrix, Notification Read Lifecycle & Admin Executive Report (`backend/app/services/enterprise_admin_service.py`, `backend/app/api/v1/research_admin.py`)
  - React SaaS `EnterprisePortfolioView.tsx`, quota/RBAC panels in `ResearchAdminView.tsx`, interactive notification drawer in `App.tsx`
  - Docker Compose config validation (`DOCKER_COMPOSE_CONFIG_VALID`), Grafana dashboard (`infra/grafana-dashboard.json`), Helm templates (`helm/templates/`), live `uvicorn` `/health` check, and headless Locust load test (`0.00%` failures)
- **Phase 6 (Completed)**:
  - Partitioned Kafka-Compatible Stream WAL, Consumer-Group Offsets, Lag Metrics, DLQ & Windowed IoT Aggregator (`data_engineering/streaming/kafka_engine.py`, `infra/kafka/docker-compose.kafka.yml`)
  - Topological DAG Executor with Retries & Recovery + Apache Airflow 2.x DAGs (`data_engineering/orchestration/dag_executor.py`, `data_engineering/airflow/dags/agricloud_dags.py`, `infra/airflow/docker-compose.airflow.yml`)
  - Distributed Chunked Map-Reduce Engine (`data_engineering/processing/distributed_runner.py`)
  - Bronze/Silver Medallion Data Lake with Gzip Partitioning, SHA-256 Checksums, Quality Gates & Lineage (`data_engineering/lake/medallion_lake.py`, `data_engineering/quality/expectations.py`)
  - Historical Star-Schema Warehouse (`DimFarm`, `DimField`, `DimCrop`, `FactAgriObservation`) & OLAP Rollups (`data_engineering/warehouse/etl_warehouse.py`, Alembic `b0cb4be297f7`, 54 total ORM tables)
  - Versioned Online & Offline Agricultural Feature Store (`data_engineering/feature_store/store.py`)
  - Data Platform REST API (`/api/v1/data-platform/*`), React `DataEngineeringView.tsx` (`Big Data & Lakehouse` tab), and `docs/DATA_ENGINEERING.md`
- **Phase 7 (Completed)**:
  - Multimodal 6-Domain Fusion Pipeline integrating Satellite, Weather, Soil, IoT, Crop History & Market Data via Phase 6 Feature Store & Warehouse (`ml/multimodal/fusion_pipeline.py`)
  - Leakage-Safe `TimeSeriesSplit` Commodity Lag Evaluation, 7-Model Benchmark Suite & SHA-256 `joblib` Artifact Serialization (`ml/evaluation/model_selector.py`)
  - Production Computer Vision (`SpatialLeafCNN`) with Image Validation, Deterministic Augmentation, Precision/Recall/F1/Confusion Matrix, Calibration Certainty & 8x8 Spatial Occlusion Saliency (`ml/vision/disease_vision_pipeline.py`, `POST /api/v1/disease/analyze-explain`)
  - MLOps Experiment Tracking (`MLExperimentRun` + `TenantKnowledgeDoc`, Alembic `8db74d1b1d46`, 56 ORM tables), Production Deploy & One-Click Rollback (`ml/mlops/model_manager.py`)
  - Expanded XAI across Multimodal & Weather Models + Minimal Counterfactual Yield Search (`ml/mlops/explainability.py`)
  - Unified 6-Domain Holistic AI Recommendation Engine (`backend/app/services/recommendation_service.py`) & Tenant-Isolated Grounded RAG Assistant with Safe Abstention (`backend/app/services/rag_service.py`)
  - Upgraded AI Studio Console (`frontend/src/components/PlatformAIView.tsx`) & Architecture Guide (`docs/PHASE7_AI_INTELLIGENCE.md`)
- **Phase 8 (Completed)**:
  - Enterprise Security & Governance: OAuth2/OIDC SSO exchange (`POST /api/v1/auth/oidc/token`), immediate JWT JTI logout revocation, granular DB `require_permissions`, production secrets validator, `Idempotency-Key` replay/conflict protection, 2 MB JSON guard, 4xx burst abuse throttling & standardized error contracts (`governance.py`, `exceptions.py`)
  - Database Performance, Cache, Resilience & Workers: N+1 elimination across `portfolio_service.py` & `etl_warehouse.py` (91 -> 6 queries on 30 fields), 4 composite tenant+timestamp indexes (`0621fbab6660`), tuned connection pooling & SQLite WAL (`session.py`), Redis-ready TTL cache (`cache.py`), 3-state circuit breakers & retry/backoff (`resilience.py`), worker idempotency keys, DLQ, backpressure & parallel pool scaling (`task_runner.py`)
  - Observability, Cloud Infrastructure & Admin UI: W3C `traceparent` tracing (`tracing.py`), expanded Prometheus metrics (`metrics.py`), `GET /health/ready`, `infra/grafana-dashboard-phase8.json`, Kubernetes HPA (`k8s/hpa.yaml`) + resource limits/probes, Docker Compose healthchecks, `docs/DISASTER_RECOVERY.md`, `/admin/system-health` + `/admin/resilience/backup-verify` APIs, and React Security & Health Dashboard in `ResearchAdminView.tsx`
- **Phase 9+ (Long-Horizon Continuation)**: Expand toward `500,000+` Production SLOC, `500+` automated tests, live Playwright E2E execution against running dev servers, live Docker Compose + Kafka + Airflow runtime boot once Docker Desktop daemon is active, and GitHub PR creation once remote & `gh` auth are configured.
