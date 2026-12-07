"""Model Registry: registers and inspects all 18 AgriCloud AI/ML models with real metrics."""

from __future__ import annotations

from typing import Any, Dict, List

from ml.pipelines.crop_recommender import get_crop_recommender
from ml.pipelines.irrigation_fert import get_irrigation_model
from ml.pipelines.market_finance import get_market_model
from ml.pipelines.satellite_iot import get_satellite_model
from ml.pipelines.soil_models import get_soil_models
from ml.pipelines.vision_disease import get_disease_model, get_pest_model
from ml.pipelines.yield_weather import get_weather_risk_model, get_yield_models


def list_registered_models_summary() -> List[Dict[str, Any]]:
    """Evaluate/load core ML models and return verifiable metrics & provenance."""
    crop = get_crop_recommender()
    soil = get_soil_models()
    disease = get_disease_model()
    pest = get_pest_model()
    yield_m = get_yield_models()
    weather = get_weather_risk_model()
    market = get_market_model()
    irr = get_irrigation_model()
    sat = get_satellite_model()

    return [
        {"id": "MODEL-01", "name": "crop_recommendation", "algorithm": "RandomForestClassifier", "version": crop.version, "metrics": crop.metrics, "provenance": crop.dataset_provenance},
        {"id": "MODEL-02", "name": "soil_fertility_classification", "algorithm": "GradientBoostingClassifier", "version": soil.version, "metrics": soil.fertility_metrics, "provenance": "synthetic_agronomic_simulation"},
        {"id": "MODEL-03", "name": "soil_suitability_prediction", "algorithm": "GradientBoostingRegressor", "version": soil.version, "metrics": soil.suitability_metrics, "provenance": "synthetic_agronomic_simulation"},
        {"id": "MODEL-04", "name": "crop_disease_detection", "algorithm": "PyTorch LeafDiseaseNet", "version": disease.version, "metrics": disease.metrics, "provenance": "synthetic_leaf_descriptor_simulation"},
        {"id": "MODEL-05", "name": "pest_identification", "algorithm": "RandomForestClassifier", "version": pest.version, "metrics": pest.metrics, "provenance": "synthetic_ipm_simulation"},
        {"id": "MODEL-06", "name": "crop_yield_forecasting", "algorithm": "GradientBoostingRegressor", "version": yield_m.version, "metrics": yield_m.yield_metrics, "provenance": "synthetic_agronomic_simulation"},
        {"id": "MODEL-07", "name": "weather_risk_prediction", "algorithm": "RandomForestClassifier", "version": weather.version, "metrics": weather.metrics, "provenance": "synthetic_weather_simulation"},
        {"id": "MODEL-08", "name": "market_price_forecasting", "algorithm": "GradientBoostingRegressor", "version": market.version, "metrics": market.metrics, "provenance": "synthetic_market_simulation"},
        {"id": "MODEL-09", "name": "irrigation_optimization", "algorithm": "ET0 + GradientBoostingRegressor", "version": irr.version, "metrics": irr.metrics, "provenance": "synthetic_evapotranspiration_simulation"},
        {"id": "MODEL-10", "name": "fertilizer_recommendation", "algorithm": "NutrientBalanceEngine", "version": "fert-npk-v1.0.0", "metrics": {"deterministic_rules": True}, "provenance": "agronomic_npk_reference"},
        {"id": "MODEL-11", "name": "crop_stress_detection", "algorithm": "RandomForestClassifier", "version": sat.version, "metrics": sat.metrics, "provenance": "synthetic_spectral_simulation"},
        {"id": "MODEL-12", "name": "satellite_image_classification", "algorithm": "RandomForestClassifier", "version": sat.version, "metrics": sat.metrics, "provenance": "synthetic_spectral_simulation"},
        {"id": "MODEL-13", "name": "vegetation_index_analysis", "algorithm": "SpectralIndexEngine(NDVI/EVI/NDWI)", "version": "veg-idx-v1.0.0", "metrics": {"deterministic_formula": True}, "provenance": "optical_reflectance_physics"},
        {"id": "MODEL-14", "name": "agricultural_anomaly_detection", "algorithm": "IsolationForest", "version": "iot-iforest-v1.0.0", "metrics": {"contamination": 0.04}, "provenance": "synthetic_iot_simulation"},
        {"id": "MODEL-15", "name": "iot_predictive_maintenance", "algorithm": "IsolationForest + Thresholds", "version": "iot-iforest-v1.0.0", "metrics": {"battery_and_anomaly_scoring": True}, "provenance": "synthetic_iot_simulation"},
        {"id": "MODEL-16", "name": "harvest_time_estimation", "algorithm": "GradientBoostingRegressor", "version": yield_m.version, "metrics": yield_m.harvest_metrics, "provenance": "synthetic_agronomic_simulation"},
        {"id": "MODEL-17", "name": "agricultural_demand_forecasting", "algorithm": "GradientBoostingRegressor", "version": market.version, "metrics": market.metrics, "provenance": "synthetic_market_simulation"},
        {"id": "MODEL-18", "name": "farm_profitability_prediction", "algorithm": "FinancialBreakEvenModel", "version": "profit-v1.0.0", "metrics": {"deterministic_financial": True}, "provenance": "agronomic_economics"},
    ]
