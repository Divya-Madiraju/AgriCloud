"""Model Lifecycle Manager: Experiment Tracking, Reproducible Serialization, Deployment & Rollback."""

from __future__ import annotations

import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional

from sqlalchemy.orm import Session

from backend.app.db.models.intelligence import AIModelRecord, MLExperimentRun, ModelVersion
from ml.evaluation.model_selector import save_model_artifact
from ml.multimodal.fusion_pipeline import MultimodalFusionModel
from ml.pipelines.crop_recommender import CropRecommenderModel
from ml.pipelines.soil_models import SoilIntelligenceModels
from ml.pipelines.yield_weather import YieldAndHarvestModels
from ml.vision.disease_vision_pipeline import ProductionVisionPipeline


def _ensure_parent_model(
    db: Session,
    model_name: str,
    task_type: str,
    algorithm: str,
    provenance: str,
    active_version: str,
) -> AIModelRecord:
    parent = db.query(AIModelRecord).filter(AIModelRecord.name == model_name).first()
    if not parent:
        parent = AIModelRecord(
            name=model_name,
            task_type=task_type,
            algorithm=algorithm,
            dataset_source=provenance,
            description=f"Managed AgriCloud model for {model_name}",
            active_version=active_version,
        )
        db.add(parent)
        db.flush()
    return parent


def run_tracked_experiment(
    db: Session,
    tenant_id: str,
    experiment_name: str,
    model_name: str,
    seed: int = 42,
    hyperparameters: Optional[Dict[str, Any]] = None,
    auto_promote: bool = False,
    artifacts_dir: str | Path = "./data/models",
) -> Dict[str, Any]:
    """Execute reproducible training with fixed seed, serialize artifact + SHA-256, and track experiment."""
    hp = dict(hyperparameters or {})
    t0 = time.perf_counter()
    version_tag = f"exp-{datetime.now(timezone.utc).strftime('%Y%m%d%H%M%S')}-s{seed}"
    art_root = Path(artifacts_dir) / model_name

    key = model_name.lower()
    if key == "crop_recommendation":
        n_est = int(hp.get("n_estimators", 120))
        model_obj = CropRecommenderModel.train(seed=seed, n_estimators=n_est)
        metrics = model_obj.metrics
        algorithm = "RandomForestClassifier"
        task_type = "classification"
        provenance = model_obj.dataset_provenance
        saved = save_model_artifact(model_obj, art_root / f"{version_tag}.joblib")
    elif key == "crop_yield_forecasting":
        model_y = YieldAndHarvestModels.train(seed=seed)
        metrics = model_y.yield_metrics
        algorithm = "GradientBoostingRegressor"
        task_type = "regression"
        provenance = "synthetic_agronomic_simulation"
        saved = save_model_artifact(model_y, art_root / f"{version_tag}.joblib")
    elif key == "soil_suitability_prediction":
        model_s = SoilIntelligenceModels.train(seed=seed)
        metrics = model_s.suitability_metrics
        algorithm = "GradientBoostingRegressor"
        task_type = "regression"
        provenance = "synthetic_agronomic_simulation"
        saved = save_model_artifact(model_s, art_root / f"{version_tag}.joblib")
    elif key == "multimodal_yield_intelligence":
        test_size = float(hp.get("test_size", 0.2))
        model_mm = MultimodalFusionModel.train(seed=seed, test_size=test_size)
        metrics = model_mm.metrics
        algorithm = "StandardScaler+GradientBoosting+RF"
        task_type = "multimodal_fusion"
        provenance = model_mm.metrics["dataset_provenance"]
        saved = save_model_artifact(model_mm, art_root / f"{version_tag}.joblib")
    elif key == "vision_leaf_disease":
        epochs = int(hp.get("epochs", 18))
        vis = ProductionVisionPipeline.train(seed=seed, epochs=epochs)
        metrics = {k: v for k, v in vis.metrics.items() if k != "confusion_matrix"}
        algorithm = "SpatialLeafCNN"
        task_type = "computer_vision"
        provenance = vis.metrics["dataset_provenance"]
        saved = vis.save_weights(art_root / f"{version_tag}.pt")
    else:
        raise ValueError(f"Experiment runner does not support model '{model_name}'")

    dur_ms = round((time.perf_counter() - t0) * 1000.0, 2)
    parent = _ensure_parent_model(
        db=db,
        model_name=model_name,
        task_type=task_type,
        algorithm=algorithm,
        provenance=provenance,
        active_version=version_tag if auto_promote else "v1.0.0",
    )
    if auto_promote:
        db.query(ModelVersion).filter(ModelVersion.model_name == model_name).update({"is_production": False})
        parent.active_version = version_tag

    ver_row = ModelVersion(
        model_name=model_name,
        version=version_tag,
        metrics=metrics,
        artifact_path=saved["artifact_path"],
        dataset_provenance=provenance,
        is_production=auto_promote,
    )
    db.add(ver_row)

    exp_row = MLExperimentRun(
        tenant_id=tenant_id,
        experiment_name=experiment_name,
        model_name=model_name,
        algorithm=algorithm,
        version=version_tag,
        random_seed=seed,
        hyperparameters=hp,
        metrics=metrics,
        dataset_provenance=provenance,
        artifact_path=saved["artifact_path"],
        artifact_sha256=saved["sha256"],
        status="completed",
        duration_ms=dur_ms,
    )
    db.add(exp_row)
    db.commit()
    db.refresh(exp_row)

    return {
        "experiment_id": exp_row.id,
        "experiment_name": exp_row.experiment_name,
        "model_name": model_name,
        "version": version_tag,
        "algorithm": algorithm,
        "random_seed": seed,
        "hyperparameters": hp,
        "metrics": metrics,
        "artifact_path": saved["artifact_path"],
        "artifact_sha256": saved["sha256"],
        "promoted_to_production": auto_promote,
        "duration_ms": dur_ms,
    }


def deploy_model_version(
    db: Session,
    model_name: str,
    version: str,
    tenant_id: Optional[str] = None,
) -> Dict[str, Any]:
    """Promote an existing registered ModelVersion to production champion."""
    target = (
        db.query(ModelVersion)
        .filter(ModelVersion.model_name == model_name, ModelVersion.version == version)
        .first()
    )
    if not target:
        raise ValueError(f"Version '{version}' not found for model '{model_name}'")

    if tenant_id is not None:
        owner_exp = (
            db.query(MLExperimentRun)
            .filter(MLExperimentRun.model_name == model_name, MLExperimentRun.version == version)
            .first()
        )
        if owner_exp and owner_exp.tenant_id != tenant_id:
            raise ValueError(f"Version '{version}' not found for model '{model_name}' in tenant")

    db.query(ModelVersion).filter(ModelVersion.model_name == model_name).update({"is_production": False})
    target.is_production = True

    parent = db.query(AIModelRecord).filter(AIModelRecord.name == model_name).first()
    previous_version = parent.active_version if parent else None
    if parent:
        parent.active_version = version

    db.commit()
    return {
        "model_name": model_name,
        "deployed_version": version,
        "previous_version": previous_version,
        "is_production": True,
        "metrics": target.metrics,
    }


def rollback_model_version(
    db: Session,
    model_name: str,
    target_version: Optional[str] = None,
    tenant_id: Optional[str] = None,
) -> Dict[str, Any]:
    """Roll back production pointer to target_version or the previous non-production version."""
    versions = (
        db.query(ModelVersion)
        .filter(ModelVersion.model_name == model_name)
        .order_by(ModelVersion.created_at.desc())
        .all()
    )
    if tenant_id is not None:
        foreign_versions = {
            row[0]
            for row in db.query(MLExperimentRun.version)
            .filter(MLExperimentRun.model_name == model_name, MLExperimentRun.tenant_id != tenant_id)
            .all()
        }
        versions = [v for v in versions if v.version not in foreign_versions]

    if len(versions) < 2 and not target_version:
        raise ValueError(f"No prior version available to roll back for '{model_name}'")

    if target_version:
        return deploy_model_version(db, model_name, target_version, tenant_id=tenant_id)

    fallback = next((v for v in versions if not v.is_production), None)
    if not fallback:
        raise ValueError(f"No standby version available for '{model_name}'")
    return deploy_model_version(db, model_name, fallback.version, tenant_id=tenant_id)


def list_tenant_experiments(db: Session, tenant_id: str, model_name: Optional[str] = None) -> List[Dict[str, Any]]:
    q = db.query(MLExperimentRun).filter(MLExperimentRun.tenant_id == tenant_id)
    if model_name:
        q = q.filter(MLExperimentRun.model_name == model_name)
    rows = q.order_by(MLExperimentRun.created_at.desc()).limit(50).all()
    return [
        {
            "id": r.id,
            "experiment_name": r.experiment_name,
            "model_name": r.model_name,
            "algorithm": r.algorithm,
            "version": r.version,
            "random_seed": r.random_seed,
            "hyperparameters": r.hyperparameters,
            "metrics": r.metrics,
            "artifact_sha256": r.artifact_sha256,
            "duration_ms": r.duration_ms,
            "created_at": r.created_at.isoformat() if r.created_at else None,
        }
        for r in rows
    ]
