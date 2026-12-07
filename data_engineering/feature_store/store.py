"""Versioned Online & Offline Agricultural Feature Store."""

from __future__ import annotations

from typing import Any, Dict, List

from sqlalchemy.orm import Session

from backend.app.db.models.agriculture import Farm, Field, SoilSample
from backend.app.db.models.intelligence import SatelliteObservation
from backend.app.db.models.operations import WeatherObservation
from backend.app.db.models.platform import IoTDevice, SensorReading
from backend.app.db.models.warehouse import FeatureStoreRecord


def materialize_field_features(
    db: Session,
    tenant_id: str,
    field: Field,
    feature_group: str = "agronomy_field_v1",
) -> FeatureStoreRecord:
    """Compute and version field-level ML features from soil, satellite, weather, and IoT stores."""
    farm = db.query(Farm).filter(Farm.id == field.farm_id, Farm.tenant_id == tenant_id).first()
    region = farm.region if farm else "global"

    soil = (
        db.query(SoilSample)
        .filter(SoilSample.tenant_id == tenant_id, SoilSample.field_id == field.id)
        .order_by(SoilSample.sampled_at.desc())
        .first()
    )
    sats = (
        db.query(SatelliteObservation)
        .filter(SatelliteObservation.tenant_id == tenant_id, SatelliteObservation.field_id == field.id)
        .order_by(SatelliteObservation.captured_at.desc())
        .limit(5)
        .all()
    )
    wx = (
        db.query(WeatherObservation)
        .filter(WeatherObservation.tenant_id == tenant_id, WeatherObservation.region == region)
        .order_by(WeatherObservation.observed_at.desc())
        .first()
    )
    devices = db.query(IoTDevice).filter(IoTDevice.tenant_id == tenant_id, IoTDevice.field_id == field.id).all()
    dev_ids = [d.id for d in devices]
    moisture_vals: List[float] = []
    if dev_ids:
        readings = (
            db.query(SensorReading)
            .filter(
                SensorReading.tenant_id == tenant_id,
                SensorReading.device_id.in_(dev_ids),
                SensorReading.metric_name == "soil_moisture",
            )
            .order_by(SensorReading.recorded_at.desc())
            .limit(10)
            .all()
        )
        moisture_vals = [r.metric_value for r in readings]

    ndvi_mean = round(sum(s.ndvi for s in sats) / len(sats), 4) if sats else 0.55
    ndvi_latest = sats[0].ndvi if sats else 0.55
    ndvi_delta = round(sats[0].ndvi - sats[-1].ndvi, 4) if len(sats) >= 2 else 0.0

    features = {
        "area_hectares": field.area_hectares,
        "slope_degrees": field.slope_degrees,
        "soil_n": soil.nitrogen_n if soil else 75.0,
        "soil_p": soil.phosphorus_p if soil else 45.0,
        "soil_k": soil.potassium_k if soil else 45.0,
        "soil_ph": soil.ph if soil else 6.5,
        "soil_suitability": soil.suitability_score if (soil and soil.suitability_score is not None) else 60.0,
        "ndvi_mean": ndvi_mean,
        "ndvi_latest": ndvi_latest,
        "ndvi_delta": ndvi_delta,
        "avg_temp_c": wx.temperature_c if wx else 25.0,
        "rainfall_mm": wx.rainfall_mm if wx else 120.0,
        "iot_moisture_avg_pct": round(sum(moisture_vals) / len(moisture_vals), 2) if moisture_vals else 28.0,
    }

    latest_ver = (
        db.query(FeatureStoreRecord)
        .filter(
            FeatureStoreRecord.tenant_id == tenant_id,
            FeatureStoreRecord.entity_id == field.id,
            FeatureStoreRecord.feature_group == feature_group,
        )
        .order_by(FeatureStoreRecord.version.desc())
        .first()
    )
    next_version = (latest_ver.version + 1) if latest_ver else 1

    rec = FeatureStoreRecord(
        tenant_id=tenant_id,
        entity_id=field.id,
        entity_type="field",
        feature_group=feature_group,
        version=next_version,
        features=features,
    )
    db.add(rec)
    db.commit()
    db.refresh(rec)
    return rec


def get_online_features(
    db: Session,
    tenant_id: str,
    entity_id: str,
    feature_group: str = "agronomy_field_v1",
) -> Dict[str, Any] | None:
    """Fetch latest materialized feature vector for online ML inference."""
    rec = (
        db.query(FeatureStoreRecord)
        .filter(
            FeatureStoreRecord.tenant_id == tenant_id,
            FeatureStoreRecord.entity_id == entity_id,
            FeatureStoreRecord.feature_group == feature_group,
        )
        .order_by(FeatureStoreRecord.version.desc())
        .first()
    )
    if not rec:
        return None
    return {
        "id": rec.id,
        "entity_id": rec.entity_id,
        "feature_group": rec.feature_group,
        "version": rec.version,
        "features": rec.features,
        "computed_at": rec.computed_at.isoformat(),
    }
