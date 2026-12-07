"""Model Versioning, Experiment Tracking & Drift-Gated Retraining Workflow."""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Any, Dict, List

from sqlalchemy.orm import Session

from backend.app.db.models.intelligence import AIModelRecord, DriftReport, ModelVersion
from ml.mlops.drift import detect_feature_drift
from ml.pipelines.crop_recommender import CropRecommenderModel
from ml.pipelines.soil_models import SoilIntelligenceModels
from ml.pipelines.yield_weather import YieldAndHarvestModels


def execute_retraining_workflow(
    db: Session,
    tenant_id: str,
    model_name: str,
    reference_values: List[float],
    current_values: List[float],
    force_retrain: bool = False,
) -> Dict[str, Any]:
    """Evaluate drift -> retrain candidate model -> validate holdout gate -> version in DB."""
    drift = detect_feature_drift(reference_values, current_values)
    db.add(
        DriftReport(
            tenant_id=tenant_id,
            model_name=model_name,
            psi_score=drift["psi_score"],
            ks_p_value=drift["ks_p_value"],
            drift_detected=drift["drift_detected"],
            retrain_triggered=bool(drift["retrain_recommended"] or force_retrain),
            details=drift,
        )
    )

    if not drift["retrain_recommended"] and not force_retrain:
        db.commit()
        return {
            "model_name": model_name,
            "retrained": False,
            "promoted": False,
            "reason": "No significant feature drift detected.",
            "drift": drift,
        }

    seed = int(datetime.now(timezone.utc).timestamp()) % 10000
    version_tag = f"v{datetime.now(timezone.utc).strftime('%Y%m%d.%H%M%S')}"

    if model_name == "crop_recommendation":
        candidate = CropRecommenderModel.train(seed=seed, n_estimators=100)
        metrics = candidate.metrics
        passed_gate = metrics["accuracy"] >= 0.85
        algorithm = "RandomForestClassifier"
        provenance = candidate.dataset_provenance
    elif model_name == "crop_yield_forecasting":
        candidate_y = YieldAndHarvestModels.train(seed=seed)
        metrics = candidate_y.yield_metrics
        passed_gate = metrics["r2"] >= 0.80
        algorithm = "GradientBoostingRegressor"
        provenance = "synthetic_agronomic_simulation"
    elif model_name == "soil_suitability_prediction":
        candidate_s = SoilIntelligenceModels.train(seed=seed)
        metrics = candidate_s.suitability_metrics
        passed_gate = metrics["r2"] >= 0.85
        algorithm = "GradientBoostingRegressor"
        provenance = "synthetic_agronomic_simulation"
    else:
        raise ValueError(f"Retraining not configured for '{model_name}'")

    parent = db.query(AIModelRecord).filter(AIModelRecord.name == model_name).first()
    if not parent:
        parent = AIModelRecord(
            name=model_name,
            task_type="classification" if "crop_recommendation" in model_name else "regression",
            algorithm=algorithm,
            dataset_source=provenance,
            description=f"Managed AgriCloud model for {model_name}",
            active_version=version_tag if passed_gate else "v1.0.0",
        )
        db.add(parent)
        db.flush()
    elif passed_gate:
        parent.active_version = version_tag

    if passed_gate:
        db.query(ModelVersion).filter(ModelVersion.model_name == model_name).update({"is_production": False})

    ver_row = ModelVersion(
        model_name=model_name,
        version=version_tag,
        metrics=metrics,
        artifact_path=f"data/models/{model_name}/{version_tag}.pkl",
        dataset_provenance=provenance,
        is_production=passed_gate,
    )
    db.add(ver_row)
    db.commit()

    return {
        "model_name": model_name,
        "retrained": True,
        "promoted": passed_gate,
        "version": version_tag,
        "metrics": metrics,
        "drift": drift,
    }
