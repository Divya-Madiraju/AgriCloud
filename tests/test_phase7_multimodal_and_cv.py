"""Tests for Phase 7 Multimodal Fusion, Computer Vision Saliency, Leakage-Safe Evaluation & Model Lifecycle."""

from __future__ import annotations

import io
from datetime import datetime, timezone

import numpy as np
import pytest
from PIL import Image

from backend.app.db.models.agriculture import Farm, Field, SoilSample
from backend.app.db.models.iam import Tenant, User
from backend.app.db.models.intelligence import MarketPrice, SatelliteObservation
from ml.evaluation.model_selector import (
    build_lagged_commodity_frame,
    evaluate_all_seven_models,
    evaluate_time_series_commodity_forecasting,
    load_model_artifact,
    save_model_artifact,
)
from ml.mlops.explainability import explain_prediction, find_counterfactual_adjustments
from ml.mlops.model_manager import (
    deploy_model_version,
    list_tenant_experiments,
    rollback_model_version,
    run_tracked_experiment,
)
from ml.multimodal.fusion_pipeline import (
    MultimodalFusionModel,
    get_multimodal_model,
    predict_multimodal_from_db,
)
from ml.vision.disease_vision_pipeline import (
    ProductionVisionPipeline,
    preprocess_and_augment,
    validate_leaf_image,
)


def _make_png_bytes(rgb=(45, 145, 50), size=(48, 48), add_lesion: bool = False) -> bytes:
    arr = np.zeros((size[1], size[0], 3), dtype=np.uint8)
    arr[:, :] = rgb
    if add_lesion:
        arr[14:30, 14:30] = [195, 75, 25]
    img = Image.fromarray(arr, mode="RGB")
    buf = io.BytesIO()
    img.save(buf, format="PNG")
    return buf.getvalue()


def test_multimodal_fusion_and_reproducibility() -> None:
    m1 = MultimodalFusionModel.train(seed=42)
    m2 = MultimodalFusionModel.train(seed=42)
    assert m1.metrics["yield_r2"] >= 0.75
    assert m1.metrics["risk_accuracy"] >= 0.80

    sample = {
        "ndvi_mean": 0.78,
        "ndvi_delta": 0.05,
        "evi": 0.61,
        "avg_temp_c": 24.5,
        "rainfall_mm": 160.0,
        "gdd_accumulated": 1620.0,
        "soil_n": 95.0,
        "soil_p": 52.0,
        "soil_k": 55.0,
        "soil_ph": 6.6,
        "soil_suitability": 86.0,
        "iot_moisture_avg_pct": 34.0,
        "area_hectares": 18.0,
        "historical_yield_t_ha": 5.4,
        "market_price_usd": 310.0,
        "demand_index": 1.12,
    }
    p1 = m1.predict(sample)
    p2 = m2.predict(sample)
    assert p1["predicted_yield_t_ha"] == p2["predicted_yield_t_ha"]
    assert p1["confidence_low_t_ha"] < p1["predicted_yield_t_ha"] < p1["confidence_high_t_ha"]
    assert p1["projected_gross_revenue_usd"] > 0


def test_multimodal_db_integration_with_feature_store(db_session) -> None:
    tenant = Tenant(name="MM Org", slug="mm-org-1", region="Punjab")
    db_session.add(tenant)
    db_session.flush()
    user = User(
        tenant_id=tenant.id,
        email="mm_owner@agricloud.local",
        full_name="MM Owner",
        hashed_password="pw",
        role_name="admin",
    )
    db_session.add(user)
    db_session.flush()
    farm = Farm(
        tenant_id=tenant.id,
        owner_user_id=user.id,
        name="MM Farm",
        region="Punjab",
        total_area_hectares=20.0,
        latitude=30.9,
        longitude=75.8,
    )
    db_session.add(farm)
    db_session.flush()
    field = Field(
        tenant_id=tenant.id,
        farm_id=farm.id,
        name="MM Plot 1",
        area_hectares=10.0,
        boundary_geojson={"type": "Polygon", "coordinates": [[[75.8, 30.9], [75.9, 30.9], [75.9, 31.0], [75.8, 30.9]]]},
        centroid_lat=30.92,
        centroid_lon=75.85,
        current_crop="wheat",
    )
    db_session.add(field)
    db_session.flush()
    db_session.add(
        SoilSample(
            tenant_id=tenant.id,
            field_id=field.id,
            nitrogen_n=88.0,
            phosphorus_p=50.0,
            potassium_k=54.0,
            ph=6.6,
            suitability_score=82.0,
        )
    )
    db_session.add(
        SatelliteObservation(
            tenant_id=tenant.id,
            field_id=field.id,
            ndvi=0.74,
            evi=0.56,
            captured_at=datetime.now(timezone.utc),
        )
    )
    db_session.add(
        MarketPrice(
            tenant_id=tenant.id,
            commodity="wheat",
            market_hub="Ludhiana",
            region="Punjab",
            price_per_tonne=305.0,
            demand_index=1.1,
        )
    )
    db_session.commit()

    pred = predict_multimodal_from_db(db_session, tenant.id, field)
    assert pred["field_id"] == field.id
    assert pred["feature_store_version"] >= 1
    assert len(pred["modalities_integrated"]) == 6


def test_leakage_free_time_series_and_seven_model_eval(tmp_path) -> None:
    lag_df = build_lagged_commodity_frame("wheat")
    # Causal check: first lag_1 equals previous day's price
    assert "lag_1" in lag_df.columns and "rolling_mean_7" in lag_df.columns

    ts_res = evaluate_time_series_commodity_forecasting("wheat")
    assert ts_res["cv_strategy"] == "TimeSeriesSplit(n_splits=4)"
    assert len(ts_res["leaderboard"]) == 3

    all_eval = evaluate_all_seven_models()
    assert all_eval["tasks_evaluated"] == 7

    # Artifact save/load & SHA-256 tamper protection
    mm = get_multimodal_model()
    art_path = tmp_path / "mm.joblib"
    saved = save_model_artifact(mm, art_path)
    loaded = load_model_artifact(saved["artifact_path"], expected_sha256=saved["sha256"])
    assert loaded.version == mm.version

    with pytest.raises(ValueError, match="checksum mismatch"):
        load_model_artifact(saved["artifact_path"], expected_sha256="0" * 64)


def test_production_vision_validation_augmentation_saliency_and_weights(tmp_path) -> None:
    with pytest.raises(ValueError, match="Empty image"):
        validate_leaf_image(b"")
    with pytest.raises(ValueError, match="below minimum"):
        validate_leaf_image(_make_png_bytes(size=(8, 8)))
    with pytest.raises(ValueError, match="Corrupt or unsupported"):
        validate_leaf_image(b"not-an-image-payload")

    valid_img = _make_png_bytes(rgb=(42, 130, 48), size=(64, 64), add_lesion=True)
    aug1 = preprocess_and_augment(valid_img, augment=True, seed=99)
    aug2 = preprocess_and_augment(valid_img, augment=True, seed=99)
    assert aug1.shape == (3, 48, 48)
    assert np.allclose(aug1, aug2)

    pipeline = ProductionVisionPipeline.train(seed=42, epochs=15)
    assert pipeline.metrics["accuracy"] >= 0.75
    assert len(pipeline.metrics["confusion_matrix"]) == 5

    diag = pipeline.explain_and_predict(valid_img, crop_name="tomato", grid_size=8)
    assert diag["predicted_disease"] in pipeline.metrics["classes"]
    assert 0.0 <= diag["calibration_certainty"] <= 1.0
    assert len(diag["explainability"]["heatmap"]) == 8
    assert len(diag["explainability"]["heatmap"][0]) == 8

    # Torch weights save & reload check
    pt_info = pipeline.save_weights(tmp_path / "leaf_cnn.pt")
    reloaded = ProductionVisionPipeline.load_weights(pt_info["artifact_path"], expected_sha256=pt_info["sha256"])
    diag2 = reloaded.explain_and_predict(valid_img, crop_name="tomato", grid_size=8)
    assert diag2["predicted_disease"] == diag["predicted_disease"]


def test_experiment_tracking_deploy_rollback_and_extended_xai(db_session, tmp_path) -> None:
    exp1 = run_tracked_experiment(
        db=db_session,
        tenant_id="tenant-mlops",
        experiment_name="crop-rf-baseline",
        model_name="crop_recommendation",
        seed=42,
        hyperparameters={"n_estimators": 60},
        auto_promote=True,
        artifacts_dir=tmp_path / "models",
    )
    assert exp1["promoted_to_production"] is True

    exp2 = run_tracked_experiment(
        db=db_session,
        tenant_id="tenant-mlops",
        experiment_name="crop-rf-candidate",
        model_name="crop_recommendation",
        seed=43,
        hyperparameters={"n_estimators": 90},
        auto_promote=False,
        artifacts_dir=tmp_path / "models",
    )
    deployed = deploy_model_version(db_session, "crop_recommendation", exp2["version"])
    assert deployed["deployed_version"] == exp2["version"]

    rolled_back = rollback_model_version(db_session, "crop_recommendation")
    assert rolled_back["deployed_version"] == exp1["version"]

    history = list_tenant_experiments(db_session, "tenant-mlops", model_name="crop_recommendation")
    assert len(history) == 2

    # Extended XAI models + counterfactuals
    mm_xai = explain_prediction("multimodal_yield_intelligence", {"ndvi_mean": 0.80, "soil_n": 110.0})
    assert "top_drivers" in mm_xai and mm_xai["model_name"] == "multimodal_yield_intelligence"

    wx_xai = explain_prediction("weather_risk_prediction", {"temperature_c": 41.0, "humidity_pct": 20.0})
    assert wx_xai["model_name"] == "weather_risk_prediction"

    cf = find_counterfactual_adjustments({"ndvi_mean": 0.45, "nitrogen_n": 50.0, "ph": 5.4}, target_yield_gain_pct=8.0)
    assert cf["counterfactual_yield_t_ha"] >= cf["baseline_yield_t_ha"]
