"""Unified 6-Domain AI Recommendation Engine with Supporting Evidence, Confidence, Assumptions & Limitations."""

from __future__ import annotations

from typing import Any, Dict

from sqlalchemy.orm import Session

from backend.app.db.models.agriculture import Farm, Field, SoilSample
from backend.app.db.models.intelligence import MarketPrice, SatelliteObservation
from backend.app.db.models.operations import DiseaseDetection, WeatherObservation
from backend.app.db.models.platform import IoTDevice, SensorReading
from ml.multimodal.fusion_pipeline import predict_multimodal_from_db
from ml.pipelines.crop_recommender import get_crop_recommender
from ml.pipelines.irrigation_fert import get_fertilizer_model, get_irrigation_model
from ml.pipelines.market_finance import predict_farm_profitability


def generate_holistic_recommendations(
    db: Session,
    tenant_id: str,
    field_id: str,
) -> Dict[str, Any]:
    """Generate holistic recommendations across all 6 agronomic & financial pillars."""
    field = db.query(Field).filter(Field.id == field_id, Field.tenant_id == tenant_id).first()
    if not field:
        raise ValueError("Field not found in tenant")

    farm = db.query(Farm).filter(Farm.id == field.farm_id, Farm.tenant_id == tenant_id).first()
    region = farm.region if farm else "global"
    crop = (field.current_crop or "wheat").lower()

    soil = (
        db.query(SoilSample)
        .filter(SoilSample.tenant_id == tenant_id, SoilSample.field_id == field.id)
        .order_by(SoilSample.sampled_at.desc())
        .first()
    )
    wx = (
        db.query(WeatherObservation)
        .filter(WeatherObservation.tenant_id == tenant_id, WeatherObservation.region == region)
        .order_by(WeatherObservation.observed_at.desc())
        .first()
    )
    sat = (
        db.query(SatelliteObservation)
        .filter(SatelliteObservation.tenant_id == tenant_id, SatelliteObservation.field_id == field.id)
        .order_by(SatelliteObservation.captured_at.desc())
        .first()
    )
    disease_scan = (
        db.query(DiseaseDetection)
        .filter(DiseaseDetection.tenant_id == tenant_id, DiseaseDetection.field_id == field.id)
        .order_by(DiseaseDetection.created_at.desc())
        .first()
    )
    mkt = (
        db.query(MarketPrice)
        .filter(MarketPrice.tenant_id == tenant_id, MarketPrice.commodity.ilike(crop))
        .order_by(MarketPrice.recorded_at.desc())
        .first()
    )

    devices = db.query(IoTDevice).filter(IoTDevice.tenant_id == tenant_id, IoTDevice.field_id == field.id).all()
    moisture_val = 28.0
    if soil and soil.moisture_pct:
        moisture_val = float(soil.moisture_pct)
    if devices:
        m_reading = (
            db.query(SensorReading)
            .filter(
                SensorReading.tenant_id == tenant_id,
                SensorReading.device_id.in_([d.id for d in devices]),
                SensorReading.metric_name == "soil_moisture",
            )
            .order_by(SensorReading.recorded_at.desc())
            .first()
        )
        if m_reading:
            moisture_val = float(m_reading.metric_value)

    n_val = float(soil.nitrogen_n if soil else 80.0)
    p_val = float(soil.phosphorus_p if soil else 48.0)
    k_val = float(soil.potassium_k if soil else 50.0)
    ph_val = float(soil.ph if soil else 6.5)
    temp_val = float(wx.temperature_c if wx else 25.5)
    hum_val = float(wx.humidity_pct if wx else 62.0)
    rain_val = float(wx.rainfall_mm if wx else 120.0)
    wind_val = float(wx.wind_speed_kmh if wx else 8.0)

    mm_pred = predict_multimodal_from_db(db, tenant_id, field)
    crop_pred = get_crop_recommender().predict(
        nitrogen_n=n_val,
        phosphorus_p=p_val,
        potassium_k=k_val,
        temperature_c=temp_val,
        humidity_pct=hum_val,
        ph=ph_val,
        rainfall_mm=rain_val,
    )
    irr_pred = get_irrigation_model().recommend(
        crop_name=crop,
        temperature_c=temp_val,
        humidity_pct=hum_val,
        wind_speed_kmh=wind_val,
        soil_moisture_pct=moisture_val,
        rainfall_forecast_mm=min(rain_val * 0.15, 25.0),
        method="drip",
    )
    fert_pred = get_fertilizer_model().recommend(
        crop_name=crop,
        soil_n=n_val,
        soil_p=p_val,
        soil_k=k_val,
        ph=ph_val,
        target_yield_t_ha=mm_pred["predicted_yield_t_ha"],
    )

    spot_price = float(mkt.price_per_tonne if mkt else 290.0)
    profit = predict_farm_profitability(
        area_hectares=field.area_hectares,
        expected_yield_t_ha=mm_pred["predicted_yield_t_ha"],
        price_per_tonne=spot_price,
        input_cost_per_ha=520.0,
    )

    data_completeness = sum(
        [soil is not None, wx is not None, sat is not None, mkt is not None, bool(devices)]
    ) / 5.0
    base_conf_penalty = 0.08 if data_completeness < 0.6 else 0.0

    # 1. Crop Selection
    rec_crop = {
        "domain": "crop_selection",
        "title": f"Optimal Crop Mix: Prioritize {crop_pred['recommended_crop'].title()}",
        "priority": "medium",
        "action": f"Primary candidate is {crop_pred['recommended_crop']} (alt: {', '.join(c['crop'] for c in crop_pred['candidates'][1:])}).",
        "supporting_data": {"soil_npk": [n_val, p_val, k_val], "ph": ph_val, "temp_c": temp_val, "candidates": crop_pred["candidates"]},
        "confidence": round(max(0.45, crop_pred["confidence"] - base_conf_penalty), 3),
        "assumptions": ["Assumes regional climate normals hold across the growing cycle.", "Assumes water infrastructure matches crop water demand."],
        "limitations": ["Does not account for multi-year pathogen buildup unless rotation logs exist."] + (["Uses default baseline weather/soil where field observations are absent."] if not soil else []),
    }

    # 2. Irrigation Schedule
    irr_prio = "high" if irr_pred["recommended_water_mm"] >= 6.0 else "low"
    rec_irr = {
        "domain": "irrigation_schedule",
        "title": f"Drip Irrigation: {irr_pred['recommended_water_mm']} mm ({irr_pred['duration_minutes']} min)",
        "priority": irr_prio,
        "action": f"Run drip irrigation for {irr_pred['duration_minutes']} minutes within next 24h; {irr_pred['rationale']}",
        "supporting_data": {"et0_mm_day": irr_pred["et0_mm_day"], "soil_moisture_pct": moisture_val, "effective_rain_mm": min(rain_val * 0.15, 25.0)},
        "confidence": round(max(0.55, 0.88 - base_conf_penalty), 3),
        "assumptions": ["Drip emitter application uniformity is >= 92%.", "Short-term rainfall offset is 15% of recent regional rainfall."],
        "limitations": ["Root-zone percolation variations in clayey pockets require physical tensiometer spot checks."],
    }

    # 3. Fertilizer Application
    rec_fert = {
        "domain": "fertilizer_application",
        "title": f"Precision NPK Plan: {fert_pred['nitrogen_kg_ha']}N-{fert_pred['phosphorus_kg_ha']}P-{fert_pred['potassium_kg_ha']}K kg/ha",
        "priority": "high" if fert_pred["nitrogen_kg_ha"] > 80.0 else "medium",
        "action": f"Apply {fert_pred['product_blend']} in 2 split doses aligned to vegetative growth.",
        "supporting_data": fert_pred,
        "confidence": round(max(0.55, 0.90 - base_conf_penalty), 3),
        "assumptions": [f"Targets multimodal yield goal of {mm_pred['predicted_yield_t_ha']} t/ha.", "Assumes standard soil CEC mineralization rates."],
        "limitations": ["Micronutrients (Zn, B, Fe) require dedicated ICP-OES lab assay beyond macro NPK."],
    }

    # 4. Disease Prevention
    high_hum = hum_val >= 80.0
    if disease_scan and disease_scan.predicted_disease != "Healthy Leaf":
        dis_prio = "high"
        dis_action = f"Active {disease_scan.predicted_disease} ({disease_scan.severity}): {disease_scan.treatment_plan}"
        dis_conf = round(float(disease_scan.confidence), 3)
    else:
        dis_prio = "medium" if high_hum else "low"
        dis_action = (
            "Elevated canopy humidity (>=80%): execute preventive Trichoderma/copper spray and scout undersides every 48h."
            if high_hum
            else "Disease risk nominal: maintain 7-day digital leaf scouting and sanitized field borders."
        )
        dis_conf = 0.81 if wx else 0.68
    rec_disease = {
        "domain": "disease_prevention",
        "title": "Fungal & Foliar Pathology Safeguard",
        "priority": dis_prio,
        "action": dis_action,
        "supporting_data": {
            "latest_scan": disease_scan.predicted_disease if disease_scan else "none_recorded",
            "humidity_pct": hum_val,
            "ndvi": sat.ndvi if sat else None,
        },
        "confidence": dis_conf,
        "assumptions": ["Assumes canopy leaf scans reflect representative sampling across field quadrants."],
        "limitations": ["Visual RGB models cannot confirm latent asymptomatic root infections."],
    }

    # 5. Harvest Planning
    harv_days = int(max(14, round(105 - (mm_pred["cross_modal_indices"]["spectral_moisture_index"] * 18))))
    rec_harvest = {
        "domain": "harvest_planning",
        "title": f"Harvest Window: ~{harv_days} days | Expected {mm_pred['predicted_yield_t_ha']} t/ha",
        "priority": "medium",
        "action": f"Schedule combine crew and grain storage ~{harv_days} days out (90% interval: {mm_pred['confidence_low_t_ha']}–{mm_pred['confidence_high_t_ha']} t/ha).",
        "supporting_data": {"multimodal_yield_t_ha": mm_pred["predicted_yield_t_ha"], "risk_tier": mm_pred["risk_tier"]},
        "confidence": round(max(0.55, mm_pred["risk_confidence"] - base_conf_penalty), 3),
        "assumptions": ["Assumes uninterrupted grain fill without late-season lodging storms."],
        "limitations": ["Phenological maturity shifts +/- 7 days under anomalous temperature spikes."],
    }

    # 6. Farm Profitability Optimization
    rec_profit = {
        "domain": "profitability_optimization",
        "title": f"Projected Net Profit: ${profit['net_profit_usd']} (ROI {profit['roi_pct']}%)",
        "priority": "high" if profit["roi_pct"] < 15.0 else "low",
        "action": (
            f"Lock forward contracts near ${spot_price}/t where break-even yield is {profit['breakeven_yield_t_ha']} t/ha; split fertilizer inputs to avoid excess urea cost."
        ),
        "supporting_data": profit,
        "confidence": round(max(0.50, 0.84 - (0.10 if not mkt else 0.0)), 3),
        "assumptions": [f"Uses spot price ${spot_price}/t and estimated $520/ha variable input cost."],
        "limitations": ["Excludes transport basis fluctuations and post-harvest cold-storage shrinkage."],
    }

    return {
        "field_id": field.id,
        "field_name": field.name,
        "crop": crop,
        "data_completeness_score": round(data_completeness, 2),
        "multimodal_summary": {
            "predicted_yield_t_ha": mm_pred["predicted_yield_t_ha"],
            "risk_tier": mm_pred["risk_tier"],
            "projected_gross_revenue_usd": mm_pred["projected_gross_revenue_usd"],
        },
        "recommendations": [rec_crop, rec_irr, rec_fert, rec_disease, rec_harvest, rec_profit],
    }
