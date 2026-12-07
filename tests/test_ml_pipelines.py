"""Independent Unit & Evaluation Tests for all 18 AI/ML Models and MLOps Drift."""

from __future__ import annotations

import io
from PIL import Image

from ml.mlops.drift import detect_feature_drift
from ml.mlops.registry import list_registered_models_summary
from ml.pipelines.crop_recommender import get_crop_recommender
from ml.pipelines.irrigation_fert import get_fertilizer_model, get_irrigation_model
from ml.pipelines.market_finance import get_market_model, predict_farm_profitability
from ml.pipelines.satellite_iot import compute_vegetation_indices, get_iot_model, get_satellite_model
from ml.pipelines.soil_models import get_soil_models
from ml.pipelines.vision_disease import get_disease_model, get_pest_model
from ml.pipelines.yield_weather import get_weather_risk_model, get_yield_models


def test_crop_recommender_accuracy_and_explainability() -> None:
    model = get_crop_recommender()
    assert model.metrics["accuracy"] >= 0.85
    assert abs(sum(model.feature_importance.values()) - 1.0) < 0.05
    res = model.predict(85, 48, 42, 24.5, 82, 6.4, 220)
    assert res["recommended_crop"] == "rice"


def test_soil_models_metrics_and_prediction() -> None:
    soil = get_soil_models()
    assert soil.fertility_metrics["accuracy"] >= 0.80
    assert soil.suitability_metrics["r2"] >= 0.85
    pred = soil.predict(110, 65, 80, 6.6, 1.0, 0.4, 30.0)
    assert pred["fertility_class"] in {"medium", "high"}
    assert 0.0 <= pred["suitability_score"] <= 100.0


def test_disease_pytorch_and_pest_models() -> None:
    dis = get_disease_model()
    assert dis.metrics["accuracy"] >= 0.85
    img = Image.new("RGB", (64, 64), color=(35, 175, 45))
    buf = io.BytesIO()
    img.save(buf, format="PNG")
    out = dis.predict_image(buf.getvalue())
    assert 0.0 <= out["confidence"] <= 1.0

    pest = get_pest_model()
    assert pest.metrics["accuracy"] >= 0.80
    p_out = pest.predict(trap_count=30, leaf_damage_pct=35.0, humidity_pct=70.0)
    assert p_out["infestation_level"] == "high"


def test_yield_weather_irrigation_fertilizer_market_and_iot() -> None:
    ym = get_yield_models()
    assert ym.yield_metrics["r2"] >= 0.80
    yp = ym.predict(0.75, 800, 23, 95, 6.5)
    assert yp["confidence_low_t_ha"] <= yp["predicted_yield_t_ha"] <= yp["confidence_high_t_ha"]

    wr = get_weather_risk_model()
    assert wr.metrics["accuracy"] >= 0.85
    assert wr.predict(0.5, 78, 2, 10)["risk_type"] == "frost"

    irr = get_irrigation_model()
    assert irr.metrics["r2"] >= 0.85
    ir_rec = irr.recommend("wheat", 30, 50, 12, 20, 0)
    assert ir_rec["recommended_water_mm"] > 0

    fert = get_fertilizer_model().recommend("maize", 40, 20, 25, 6.5, 6.0)
    assert fert["nitrogen_kg_ha"] > 0

    mkt = get_market_model()
    fc = mkt.forecast("wheat", horizon_days=5)
    assert len(fc["forecast"]) == 5

    prof = predict_farm_profitability(10, 5, 250, 600)
    assert prof["net_profit_usd"] == 6500.0

    veg = compute_vegetation_indices(red=0.07, nir=0.52, blue=0.05, swir=0.20)
    assert veg["ndvi"] > 0.6

    sat = get_satellite_model()
    assert sat.classify(0.72, 0.55, 0.22, 4.0) == "healthy_cropland"

    iot = get_iot_model()
    assert iot.evaluate_reading("soil_moisture", 98.0)["is_anomaly"] is True


def test_mlops_registry_and_drift() -> None:
    models = list_registered_models_summary()
    assert len(models) == 18
    drift = detect_feature_drift([10, 11, 12, 13, 14, 15], [10, 11, 12, 13, 14, 15])
    assert drift["drift_detected"] is False
    shifted = detect_feature_drift([1, 2, 3, 4, 5, 6], [20, 21, 22, 23, 24, 25])
    assert shifted["drift_detected"] is True
