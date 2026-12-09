"""Phase 6 Data Engineering & Big Data REST API: Lakehouse, Warehouse, Feature Store, Quality, Pipelines, Streams."""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Any, Dict, List, Optional

from fastapi import APIRouter, Depends, HTTPException, Query, status
from pydantic import BaseModel, Field as PydanticField
from sqlalchemy.orm import Session

from backend.app.api.deps import get_current_user
from backend.app.db.models.agriculture import Field
from backend.app.db.models.iam import User
from backend.app.db.models.platform import DataLineageEdge
from backend.app.db.models.warehouse import (
    DataLakePartition,
    DataQualityReport,
    PipelineRun,
    PipelineTaskRun,
)
from backend.app.db.session import get_db
from data_engineering.airflow.dags.agricloud_dags import build_agricloud_dags
from data_engineering.feature_store.store import get_online_features, materialize_field_features
from data_engineering.lake.medallion_lake import MedallionDataLake
from data_engineering.processing.distributed_runner import distributed_sensor_aggregation
from data_engineering.quality.expectations import run_and_persist_quality_check
from data_engineering.streaming.kafka_engine import GLOBAL_STREAM_BROKER, compute_windowed_iot_aggregates
from data_engineering.warehouse.etl_warehouse import query_warehouse_olap, run_warehouse_elt

router = APIRouter(prefix="/data-platform", tags=["Data Platform (Phase 6)"])


class BronzeIngestRequest(BaseModel):
    domain: str = PydanticField(..., min_length=2, max_length=64)
    records: List[Dict[str, Any]] = PydanticField(..., min_length=1)
    version: Optional[str] = PydanticField(default=None, max_length=24)


class PromoteSilverRequest(BaseModel):
    required_fields: List[str] = PydanticField(default_factory=list)
    quality_rules: List[Dict[str, Any]] = PydanticField(default_factory=list)


class QualityCheckRequest(BaseModel):
    dataset_name: str = PydanticField(..., min_length=2, max_length=120)
    domain: str = PydanticField(..., min_length=2, max_length=64)
    rows: List[Dict[str, Any]] = PydanticField(default_factory=list)
    rules: List[Dict[str, Any]] = PydanticField(default_factory=list)


class PipelineTriggerRequest(BaseModel):
    context: Dict[str, Any] = PydanticField(default_factory=dict)
    trigger_type: str = PydanticField(default="manual", max_length=32)


class StreamProduceRequest(BaseModel):
    topic: str = PydanticField(default="iot.telemetry", min_length=2, max_length=80)
    key: str = PydanticField(..., min_length=1, max_length=120)
    value: Dict[str, Any] = PydanticField(default_factory=dict)


class StreamConsumeRequest(BaseModel):
    topic: str = PydanticField(default="iot.telemetry", min_length=2, max_length=80)
    consumer_group: str = PydanticField(default="agricloud-default", min_length=1, max_length=80)
    max_records: int = PydanticField(default=100, ge=1, le=2000)
    commit: bool = True


class DistributedAggRequest(BaseModel):
    records: List[Dict[str, Any]] = PydanticField(default_factory=list)
    num_workers: int = PydanticField(default=4, ge=1, le=16)


def _tenant_topic(tenant_id: str, topic: str) -> str:
    return f"tenant.{tenant_id}.{topic}"


def _serialize_partition(p: DataLakePartition) -> Dict[str, Any]:
    return {
        "id": p.id,
        "zone": p.zone,
        "domain": p.domain,
        "partition_key": p.partition_key,
        "version": p.version,
        "storage_uri": p.storage_uri,
        "checksum_sha256": p.checksum_sha256,
        "row_count": p.row_count,
        "size_bytes": p.size_bytes,
        "created_at": p.created_at.isoformat() if p.created_at else None,
    }


def _execute_and_persist_dag(
    db: Session,
    tenant_id: str,
    dag_id: str,
    trigger_type: str,
    context: Dict[str, Any],
) -> Dict[str, Any]:
    dags = build_agricloud_dags()
    if dag_id not in dags:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=f"Unknown DAG '{dag_id}'")

    dag = dags[dag_id]
    run_ctx = dict(context)
    run_ctx.setdefault("iot_topic", _tenant_topic(tenant_id, "iot.telemetry"))

    started_dt = datetime.now(timezone.utc)
    exec_res = dag.execute(run_ctx)
    completed_dt = datetime.now(timezone.utc)

    run_row = PipelineRun(
        tenant_id=tenant_id,
        dag_id=dag_id,
        status=exec_res["status"],
        trigger_type=trigger_type,
        execution_order=exec_res["execution_order"],
        summary={"dag_id": dag_id, "task_count": len(exec_res["tasks"]), "context_keys": sorted(run_ctx.keys())},
        started_at=started_dt,
        completed_at=completed_dt,
    )
    db.add(run_row)
    db.flush()

    task_rows: List[Dict[str, Any]] = []
    for tid, t_info in exec_res["tasks"].items():
        tr = PipelineTaskRun(
            tenant_id=tenant_id,
            pipeline_run_id=run_row.id,
            task_id=tid,
            status=t_info["status"],
            attempts=int(t_info["attempts"]),
            duration_ms=float(t_info["duration_ms"]),
            error_message=t_info.get("error"),
        )
        db.add(tr)
        task_rows.append(
            {
                "task_id": tid,
                "status": tr.status,
                "attempts": tr.attempts,
                "duration_ms": tr.duration_ms,
                "error_message": tr.error_message,
                "output": t_info.get("output", {}),
            }
        )

    db.commit()
    db.refresh(run_row)
    return {
        "id": run_row.id,
        "dag_id": run_row.dag_id,
        "status": run_row.status,
        "trigger_type": run_row.trigger_type,
        "execution_order": run_row.execution_order,
        "started_at": run_row.started_at.isoformat(),
        "completed_at": run_row.completed_at.isoformat() if run_row.completed_at else None,
        "tasks": task_rows,
    }


@router.post("/lake/ingest-bronze", status_code=status.HTTP_201_CREATED)
def ingest_bronze_partition(
    payload: BronzeIngestRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> Dict[str, Any]:
    """Ingest raw JSON records into a gzip-compressed, SHA-256 verified Bronze partition."""
    lake = MedallionDataLake()
    part = lake.ingest_bronze(
        db=db,
        tenant_id=current_user.tenant_id,
        domain=payload.domain,
        records=payload.records,
        version=payload.version,
    )
    return _serialize_partition(part)


@router.post("/lake/promote/{partition_id}")
def promote_bronze_partition(
    partition_id: str,
    payload: PromoteSilverRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> Dict[str, Any]:
    """Validate and quality-check a Bronze partition, promoting clean deduplicated rows to Silver."""
    part = (
        db.query(DataLakePartition)
        .filter(DataLakePartition.id == partition_id, DataLakePartition.tenant_id == current_user.tenant_id)
        .first()
    )
    if not part:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Lake partition not found in tenant")
    if part.zone != "bronze":
        raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_CONTENT, detail="Only bronze partitions can be promoted to silver")

    lake = MedallionDataLake()
    return lake.promote_bronze_to_silver(
        db=db,
        tenant_id=current_user.tenant_id,
        bronze_partition=part,
        required_fields=payload.required_fields,
        quality_rules=payload.quality_rules,
    )


@router.get("/lake/partitions")
def list_lake_partitions(
    zone: Optional[str] = Query(default=None),
    domain: Optional[str] = Query(default=None),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> Dict[str, Any]:
    """List tenant-scoped Medallion Data Lake partitions across Bronze/Silver/Gold zones."""
    q = db.query(DataLakePartition).filter(DataLakePartition.tenant_id == current_user.tenant_id)
    if zone:
        q = q.filter(DataLakePartition.zone == zone)
    if domain:
        q = q.filter(DataLakePartition.domain == domain)
    rows = q.order_by(DataLakePartition.created_at.desc()).limit(100).all()
    return {"total": len(rows), "items": [_serialize_partition(r) for r in rows]}


@router.post("/warehouse/run-elt")
def trigger_warehouse_elt(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> Dict[str, Any]:
    """Execute ELT load from operational tables into Star Schema dimensions and facts."""
    return run_warehouse_elt(db=db, tenant_id=current_user.tenant_id)


@router.get("/warehouse/olap")
def get_warehouse_olap(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> Dict[str, Any]:
    """Query historical Star Schema OLAP aggregations grouped by region and crop."""
    return query_warehouse_olap(db=db, tenant_id=current_user.tenant_id)


@router.post("/feature-store/materialize/{field_id}", status_code=status.HTTP_201_CREATED)
def materialize_features(
    field_id: str,
    feature_group: str = Query(default="agronomy_field_v1"),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> Dict[str, Any]:
    """Compute and version field-level agronomy features into the online/offline feature store."""
    fld = db.query(Field).filter(Field.id == field_id, Field.tenant_id == current_user.tenant_id).first()
    if not fld:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Field not found in tenant")

    rec = materialize_field_features(
        db=db,
        tenant_id=current_user.tenant_id,
        field=fld,
        feature_group=feature_group,
    )
    return {
        "id": rec.id,
        "entity_id": rec.entity_id,
        "entity_type": rec.entity_type,
        "feature_group": rec.feature_group,
        "version": rec.version,
        "features": rec.features,
        "computed_at": rec.computed_at.isoformat(),
    }


@router.get("/feature-store/{entity_id}")
def fetch_online_features(
    entity_id: str,
    feature_group: str = Query(default="agronomy_field_v1"),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> Dict[str, Any]:
    """Retrieve the latest materialized feature vector for online ML inference."""
    res = get_online_features(
        db=db,
        tenant_id=current_user.tenant_id,
        entity_id=entity_id,
        feature_group=feature_group,
    )
    if not res:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="No materialized features found for entity")
    return res


@router.post("/quality/check", status_code=status.HTTP_201_CREATED)
def execute_quality_check(
    payload: QualityCheckRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> Dict[str, Any]:
    """Evaluate declarative quality expectations and persist an immutable DataQualityReport."""
    rep = run_and_persist_quality_check(
        db=db,
        tenant_id=current_user.tenant_id,
        dataset_name=payload.dataset_name,
        domain=payload.domain,
        rows=payload.rows,
        rules=payload.rules,
    )
    return {
        "id": rep.id,
        "dataset_name": rep.dataset_name,
        "domain": rep.domain,
        "row_count": rep.row_count,
        "rules_passed": rep.rules_passed,
        "rules_failed": rep.rules_failed,
        "quality_score": rep.quality_score,
        "passed": rep.passed,
        "rule_results": rep.rule_results,
        "created_at": rep.created_at.isoformat() if rep.created_at else None,
    }


@router.get("/quality/reports")
def list_quality_reports(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> Dict[str, Any]:
    """List data quality audit reports for the authenticated tenant."""
    rows = (
        db.query(DataQualityReport)
        .filter(DataQualityReport.tenant_id == current_user.tenant_id)
        .order_by(DataQualityReport.created_at.desc())
        .limit(50)
        .all()
    )
    return {
        "total": len(rows),
        "items": [
            {
                "id": r.id,
                "dataset_name": r.dataset_name,
                "domain": r.domain,
                "row_count": r.row_count,
                "rules_passed": r.rules_passed,
                "rules_failed": r.rules_failed,
                "quality_score": r.quality_score,
                "passed": r.passed,
                "rule_results": r.rule_results,
                "created_at": r.created_at.isoformat() if r.created_at else None,
            }
            for r in rows
        ],
    }


@router.post("/pipelines/run/{dag_id}", status_code=status.HTTP_201_CREATED)
def run_pipeline_dag(
    dag_id: str,
    payload: PipelineTriggerRequest = PipelineTriggerRequest(),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> Dict[str, Any]:
    """Trigger a topological Airflow/Workflow DAG run and persist task execution telemetry."""
    return _execute_and_persist_dag(
        db=db,
        tenant_id=current_user.tenant_id,
        dag_id=dag_id,
        trigger_type=payload.trigger_type,
        context=payload.context,
    )


@router.post("/pipelines/runs/{run_id}/retry", status_code=status.HTTP_201_CREATED)
def retry_pipeline_run(
    run_id: str,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> Dict[str, Any]:
    """Retry a previous pipeline run for automated failure recovery."""
    prev = (
        db.query(PipelineRun)
        .filter(PipelineRun.id == run_id, PipelineRun.tenant_id == current_user.tenant_id)
        .first()
    )
    if not prev:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Pipeline run not found in tenant")

    res = _execute_and_persist_dag(
        db=db,
        tenant_id=current_user.tenant_id,
        dag_id=prev.dag_id,
        trigger_type="retry",
        context={},
    )
    res["retried_from_run_id"] = prev.id
    return res


@router.get("/pipelines/runs")
def list_pipeline_runs(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> Dict[str, Any]:
    """List DAG pipeline runs, task statuses, and registered Airflow-compatible DAG definitions."""
    dags = build_agricloud_dags()
    runs = (
        db.query(PipelineRun)
        .filter(PipelineRun.tenant_id == current_user.tenant_id)
        .order_by(PipelineRun.started_at.desc())
        .limit(30)
        .all()
    )
    run_ids = [r.id for r in runs]
    tasks_by_run: Dict[str, List[Dict[str, Any]]] = {rid: [] for rid in run_ids}
    if run_ids:
        t_rows = (
            db.query(PipelineTaskRun)
            .filter(PipelineTaskRun.tenant_id == current_user.tenant_id, PipelineTaskRun.pipeline_run_id.in_(run_ids))
            .all()
        )
        for tr in t_rows:
            tasks_by_run[tr.pipeline_run_id].append(
                {
                    "task_id": tr.task_id,
                    "status": tr.status,
                    "attempts": tr.attempts,
                    "duration_ms": tr.duration_ms,
                    "error_message": tr.error_message,
                }
            )

    return {
        "available_dags": [
            {"dag_id": d.dag_id, "schedule": d.schedule, "tasks": d.topological_order()}
            for d in dags.values()
        ],
        "runs": [
            {
                "id": r.id,
                "dag_id": r.dag_id,
                "status": r.status,
                "trigger_type": r.trigger_type,
                "execution_order": r.execution_order,
                "started_at": r.started_at.isoformat() if r.started_at else None,
                "completed_at": r.completed_at.isoformat() if r.completed_at else None,
                "tasks": tasks_by_run.get(r.id, []),
            }
            for r in runs
        ],
    }


@router.get("/lineage")
def get_tenant_lineage(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> Dict[str, Any]:
    """Return directed acyclic dataset lineage nodes and transformation edges for the tenant."""
    edges = (
        db.query(DataLineageEdge)
        .filter(DataLineageEdge.tenant_id == current_user.tenant_id)
        .order_by(DataLineageEdge.created_at.desc())
        .limit(100)
        .all()
    )
    nodes = sorted({e.source_dataset_id for e in edges} | {e.target_dataset_id for e in edges})
    return {
        "nodes": nodes,
        "edges": [
            {
                "id": e.id,
                "source": e.source_dataset_id,
                "target": e.target_dataset_id,
                "transformation": e.transformation_name,
                "pipeline_run_id": e.pipeline_run_id,
            }
            for e in edges
        ],
    }


@router.post("/streams/produce", status_code=status.HTTP_201_CREATED)
def produce_stream_event(
    payload: StreamProduceRequest,
    current_user: User = Depends(get_current_user),
) -> Dict[str, Any]:
    """Produce a keyed event into a partitioned Kafka-compatible WAL stream topic."""
    scoped = _tenant_topic(current_user.tenant_id, payload.topic)
    rec = GLOBAL_STREAM_BROKER.produce(topic=scoped, key=payload.key, value=payload.value)
    return {
        "topic": payload.topic,
        "partition": rec.partition,
        "offset": rec.offset,
        "key": rec.key,
        "timestamp": rec.timestamp,
    }


@router.post("/streams/consume")
def consume_stream_events(
    payload: StreamConsumeRequest,
    current_user: User = Depends(get_current_user),
) -> Dict[str, Any]:
    """Consume uncommitted records for a consumer group and compute windowed IoT rollups."""
    scoped = _tenant_topic(current_user.tenant_id, payload.topic)
    res = GLOBAL_STREAM_BROKER.consume_group(
        topic=scoped,
        consumer_group=payload.consumer_group,
        max_records=payload.max_records,
        commit=payload.commit,
    )
    agg = compute_windowed_iot_aggregates(res["records"])
    return {
        "topic": payload.topic,
        "consumer_group": res["consumer_group"],
        "consumed_count": res["consumed_count"],
        "dlq_routed": res["dlq_routed"],
        "records": res["records"],
        "window_aggregates": agg,
    }


@router.get("/streams/metrics")
def get_stream_metrics(
    topic: str = Query(default="iot.telemetry"),
    consumer_group: str = Query(default="agricloud-default"),
    current_user: User = Depends(get_current_user),
) -> Dict[str, Any]:
    """Inspect stream partition offsets, high watermarks, consumer lag, and DLQ counts."""
    scoped = _tenant_topic(current_user.tenant_id, topic)
    metrics = GLOBAL_STREAM_BROKER.get_topic_metrics(topic=scoped, consumer_group=consumer_group)
    metrics["topic"] = topic
    metrics["consumer_group"] = consumer_group
    metrics["total_committed"] = sum(p["committed_offset"] for p in metrics.get("partition_stats", []))
    return metrics


@router.post("/processing/sensor-aggregate")
def run_distributed_aggregation(
    payload: DistributedAggRequest,
    current_user: User = Depends(get_current_user),
) -> Dict[str, Any]:
    """Execute multi-worker distributed map-reduce aggregation over large sensor batches."""
    del current_user
    return distributed_sensor_aggregation(records=payload.records, num_workers=payload.num_workers)
