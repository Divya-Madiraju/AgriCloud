"""Modules 25 & 26: MLOps Model Registry, Drift Detection, Data Engineering & Integration Hub."""

from __future__ import annotations

from typing import List

from fastapi import APIRouter, Body, Depends
from sqlalchemy.orm import Session

from backend.app.api.deps import get_current_user, require_roles
from backend.app.db.models.iam import User
from backend.app.db.models.intelligence import DriftReport
from backend.app.db.models.platform import DataLineageEdge, DatasetRecord
from backend.app.db.session import get_db
from data_engineering.kafka_adapters import AIRFLOW_DAG_REGISTRY, STREAM_BUS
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
