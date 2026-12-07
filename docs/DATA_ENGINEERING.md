# AgriCloud Phase 6: Advanced Data Engineering & Big Data Architecture

## 1. Overview

AgriCloud Phase 6 extends the enterprise agricultural platform with an integrated, tenant-isolated Lakehouse, Streaming, Orchestration, Feature Store, Data Quality, and Star-Schema Warehouse stack.

## 2. Architecture Components

| Layer | Module | Capabilities | Persistence / Infrastructure |
| :--- | :--- | :--- | :--- |
| **Streaming** | `data_engineering/streaming/kafka_engine.py` | SHA-256 hash partitioning, disk WAL, consumer-group offsets, lag computation, DLQ (`.dlq`), windowed IoT rollups, optional `confluent_kafka` driver | `./data/streams/` + [`infra/kafka/docker-compose.kafka.yml`](file:///c:/Users/JK/Desktop/AI-POWERED%20AGRICULTURE%20INTELLIGENCE%20CLOUD/infra/kafka/docker-compose.kafka.yml) |
| **Orchestration** | `data_engineering/orchestration/dag_executor.py`, `data_engineering/airflow/dags/agricloud_dags.py` | Kahn's topological sort, cycle detection, exponential retries, `upstream_failed` propagation, native Apache Airflow 2.x DAG bindings | `pipeline_runs`, `pipeline_task_runs` + [`infra/airflow/docker-compose.airflow.yml`](file:///c:/Users/JK/Desktop/AI-POWERED%20AGRICULTURE%20INTELLIGENCE%20CLOUD/infra/airflow/docker-compose.airflow.yml) |
| **Distributed Compute** | `data_engineering/processing/distributed_runner.py` | Chunked multi-worker map-reduce execution across partitioned shards | ThreadPoolExecutor parallel workers |
| **Medallion Data Lake** | `data_engineering/lake/medallion_lake.py` | Date-partitioned (`year=/month=/day=`) gzip JSONL Bronze -> Silver promotion with SHA-256 checksums, deduplication, and quality gates | `./data/lake/` + `data_lake_partitions`, `dataset_records` |
| **Data Quality Engine** | `data_engineering/quality/expectations.py` | Declarative `not_null`, `range`, `allowed_values`, and `unique` checks persisted with rule-level diagnostics | `data_quality_reports` |
| **Data Warehouse** | `data_engineering/warehouse/etl_warehouse.py` | Star-schema ELT (`dw_dim_farms`, `dw_dim_fields`, `dw_dim_crops`, `dw_fact_agri_observations`) with regional/crop OLAP rollups | PostgreSQL / SQLite Star Schema |
| **Feature Store** | `data_engineering/feature_store/store.py` | Versioned online & offline field feature vectors (soil, NDVI trends, weather, IoT moisture) | `feature_store_records` |
| **Lineage & Catalog** | `data_engineering/lineage.py`, `backend/app/api/v1/data_platform.py` | Acyclic lineage graph (`DataLineageEdge`) automatically updated on Bronze -> Silver promotion + REST & React SVG viewer | `data_lineage_edges`, `dataset_records` |

## 3. REST API Endpoints (`/api/v1/data-platform/*`)

- `POST /lake/ingest-bronze`, `POST /lake/promote/{partition_id}`, `GET /lake/partitions`
- `POST /warehouse/run-elt`, `GET /warehouse/olap`
- `POST /feature-store/materialize/{field_id}`, `GET /feature-store/{entity_id}`
- `POST /quality/check`, `GET /quality/reports`
- `POST /pipelines/run/{dag_id}`, `POST /pipelines/runs/{run_id}/retry`, `GET /pipelines/runs`
- `GET /lineage`
- `POST /streams/produce`, `POST /streams/consume`, `GET /streams/metrics`
- `POST /processing/sensor-aggregate`

## 4. Running Optional Cluster Services

- **Kafka KRaft Broker + UI**:
  `docker compose -f infra/kafka/docker-compose.kafka.yml up -d`
- **Apache Airflow Standalone**:
  `docker compose -f infra/airflow/docker-compose.airflow.yml up -d`
