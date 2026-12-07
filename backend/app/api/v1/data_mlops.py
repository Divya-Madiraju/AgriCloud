"""Modules 25 & 26: MLOps Model Registry, Drift Detection, Data Engineering & Integration Hub."""

from __future__ import annotations

from typing import Any, Dict, List

from fastapi import APIRouter, Body, Depends, HTTPException
from sqlalchemy.orm import Session

from backend.app.api.deps import get_current_user, require_roles
from backend.app.db.models.iam import User
from backend.app.db.models.intelligence import DriftReport
from backend.app.db.models.platform import DataLineageEdge, DatasetRecord
from backend.app.db.session import get_db
from backend.app.workers.task_runner import TASK_REGISTRY
from data_engineering.kafka_adapters import AIRFLOW_DAG_REGISTRY, STREAM_BUS
from data_engineering.lineage import LineageCycleError, LineageGraph
from data_engineering.profiler import profile_dataset
from ml.mlops.drift import detect_feature_drift
from ml.mlops.registry import list_registered_models_summary

router = APIRouter(tags=["25 & 26. MLOps & Data Engineering"])


@router.get("/mlops/models")
def get_ml_models_registry(_current_user: User = Depends(get_current_user)) -> list:
    """Return all 18 AgriCloud AI/ML models with real evaluation metrics and dataset provenance."""
    return list_registered_models_summary()


@router.post("/mlops/drift-check")
def run_drift_check(
    model_name: str = Body(...),
    reference_values: List[float] = Body(...),
    current_values: List[float] = Body(...),
    current_user: User = Depends(require_roles("admin", "researcher", "agronomist", "analyst")),
    db: Session = Depends(get_db),
) -> dict:
    """Run PSI + KS drift test and log result to drift_reports."""
    res = detect_feature_drift(reference_values, current_values)
    report = DriftReport(
        tenant_id=current_user.tenant_id,
        model_name=model_name,
        psi_score=res["psi_score"],
        ks_p_value=res["ks_p_value"],
        drift_detected=res["drift_detected"],
        retrain_triggered=res["retrain_recommended"],
        details=res,
    )
    db.add(report)
    db.commit()
    return res


@router.get("/data-engineering/catalog")
def get_data_catalog(current_user: User = Depends(get_current_user), db: Session = Depends(get_db)) -> dict:
    datasets = db.query(DatasetRecord).filter(DatasetRecord.tenant_id == current_user.tenant_id).all()
    edges = db.query(DataLineageEdge).filter(DataLineageEdge.tenant_id == current_user.tenant_id).all()
    return {
        "datasets": [
            {
                "id": d.id,
                "name": d.name,
                "domain": d.domain,
                "version": d.version,
                "row_count": d.row_count,
                "quality_score": d.quality_score,
                "provenance_type": d.provenance_type,
            }
            for d in datasets
        ],
        "lineage_edges": [
            {"source": e.source_dataset_id, "target": e.target_dataset_id, "transform": e.transformation_name}
            for e in edges
        ],
        "airflow_dags": AIRFLOW_DAG_REGISTRY,
        "recent_stream_events": STREAM_BUS.consume("iot.telemetry", limit=15),
    }


@router.post("/data-engineering/profile")
def profile_tabular_data(
    records: List[Dict[str, Any]] = Body(...),
    _current_user: User = Depends(get_current_user),
) -> Dict[str, Any]:
    """Profile uploaded tabular records and infer column types & statistics."""
    return profile_dataset(records)


@router.post("/data-engineering/lineage")
def register_lineage_edge(
    source_dataset_id: str = Body(...),
    target_dataset_id: str = Body(...),
    transformation_name: str = Body(...),
    pipeline_run_id: str = Body(default="manual-run"),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> Dict[str, Any]:
    """Register a dataset lineage edge while enforcing acyclic DAG invariants."""
    existing = db.query(DataLineageEdge).filter(DataLineageEdge.tenant_id == current_user.tenant_id).all()
    graph = LineageGraph((e.source_dataset_id, e.target_dataset_id) for e in existing)
    try:
        graph.add_edge(source_dataset_id, target_dataset_id)
    except LineageCycleError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc

    edge = DataLineageEdge(
        tenant_id=current_user.tenant_id,
        source_dataset_id=source_dataset_id,
        target_dataset_id=target_dataset_id,
        transformation_name=transformation_name,
        pipeline_run_id=pipeline_run_id,
    )
    db.add(edge)
    db.commit()
    return {
        "source_dataset_id": source_dataset_id,
        "target_dataset_id": target_dataset_id,
        "downstream": graph.get_downstream(source_dataset_id),
        "upstream": graph.get_upstream(target_dataset_id),
    }


@router.post("/workers/jobs/dispatch")
def dispatch_background_job(
    task_name: str = Body(...),
    payload: Dict[str, Any] = Body(default_factory=dict),
    current_user: User = Depends(get_current_user),
) -> Dict[str, Any]:
    """Dispatch an agricultural background job (NDVI batch recompute, ML drift audit)."""
    try:
        job = TASK_REGISTRY.dispatch(task_name=task_name, tenant_id=current_user.tenant_id, payload=payload)
    except KeyError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    return {
        "job_id": job.job_id,
        "task_name": job.task_name,
        "status": job.status,
        "result": job.result,
        "error": job.error,
    }


@router.get("/workers/jobs/{job_id}")
def get_background_job_status(
    job_id: str,
    current_user: User = Depends(get_current_user),
) -> Dict[str, Any]:
    job = TASK_REGISTRY.get_job(job_id=job_id, tenant_id=current_user.tenant_id)
    if not job:
        raise HTTPException(status_code=404, detail="Job not found in tenant")
    return {
        "job_id": job.job_id,
        "task_name": job.task_name,
        "status": job.status,
        "result": job.result,
        "retries": job.retries,
    }
