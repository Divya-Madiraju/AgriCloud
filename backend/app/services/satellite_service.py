"""Satellite Time-Series Analytics, Geospatial Anomaly Detection & Multi-Field Comparison."""

from __future__ import annotations

import math
from datetime import datetime, timezone
from typing import Any, Dict, List

from sqlalchemy.orm import Session

from backend.app.db.models.agriculture import Field
from backend.app.db.models.intelligence import SatelliteObservation
from backend.app.db.models.platform import Notification
from ml.pipelines.satellite_iot import compute_vegetation_indices, get_satellite_model


def build_field_vegetation_timeseries(db: Session, tenant_id: str, field_id: str) -> Dict[str, Any]:
    """Build chronological NDVI/EVI/NDWI series with period delta & Z-score anomaly detection."""
    obs_list = (
        db.query(SatelliteObservation)
        .filter(SatelliteObservation.tenant_id == tenant_id, SatelliteObservation.field_id == field_id)
        .order_by(SatelliteObservation.captured_at.asc())
        .all()
    )
    if not obs_list:
        return {
            "field_id": field_id,
            "observation_count": 0,
            "ndvi_mean": 0.0,
            "latest_ndvi": None,
            "ndvi_delta": 0.0,
            "anomaly_count": 0,
            "series": [],
        }

    ndvi_vals = [o.ndvi for o in obs_list]
    mean_ndvi = sum(ndvi_vals) / len(ndvi_vals)
    var_ndvi = sum((v - mean_ndvi) ** 2 for v in ndvi_vals) / max(1, len(ndvi_vals))
    std_ndvi = math.sqrt(var_ndvi)

    series: List[Dict[str, Any]] = []
    anomaly_count = 0
    prev_ndvi: float | None = None

    for o in obs_list:
        delta = round(o.ndvi - prev_ndvi, 4) if prev_ndvi is not None else 0.0
        z_score = round((o.ndvi - mean_ndvi) / std_ndvi, 3) if std_ndvi > 1e-6 else 0.0
        is_anomaly = (z_score <= -1.75) or (delta <= -0.15) or (o.stress_index >= 0.70)
        if is_anomaly:
            anomaly_count += 1
        series.append(
            {
                "id": o.id,
                "captured_at": o.captured_at.isoformat(),
                "provider": o.provider,
                "ndvi": o.ndvi,
                "evi": o.evi,
                "ndwi": o.ndwi,
                "stress_index": o.stress_index,
                "land_cover_class": o.land_cover_class,
                "ndvi_delta": delta,
                "z_score": z_score,
                "is_anomaly": is_anomaly,
            }
        )
        prev_ndvi = o.ndvi

    latest = series[-1]
    return {
        "field_id": field_id,
        "observation_count": len(series),
        "ndvi_mean": round(mean_ndvi, 4),
        "latest_ndvi": latest["ndvi"],
        "ndvi_delta": latest["ndvi_delta"],
        "anomaly_count": anomaly_count,
        "health_status": "stressed" if latest["is_anomaly"] or latest["ndvi"] < 0.35 else "healthy",
        "series": series,
    }


def batch_ingest_satellite_scenes(
    db: Session,
    tenant_id: str,
    field: Field,
    scenes: List[Dict[str, Any]],
) -> Dict[str, Any]:
    """Process and store a batch of multispectral scenes, emitting alerts on vegetation anomalies."""
    sat_clf = get_satellite_model()
    ingested_ids: List[str] = []
    anomalies_flagged = 0

    for scene in scenes:
        red = float(scene.get("red_band", 0.08))
        nir = float(scene.get("nir_band", 0.48))
        blue = float(scene.get("blue_band", 0.05))
        swir = float(scene.get("swir_band", 0.22))
        cloud = float(scene.get("cloud_cover_pct", 5.0))
        provider = str(scene.get("provider", "sentinel-2"))
        captured_raw = scene.get("captured_at")
        captured_at = (
            datetime.fromisoformat(captured_raw)
            if isinstance(captured_raw, str)
            else datetime.now(timezone.utc)
        )

        idx = compute_vegetation_indices(red=red, nir=nir, blue=blue, swir=swir)
        ml_class = sat_clf.classify(idx["ndvi"], idx["evi"], idx["ndwi"], cloud)

        obs = SatelliteObservation(
            tenant_id=tenant_id,
            field_id=field.id,
            provider=provider,
            ndvi=idx["ndvi"],
            evi=idx["evi"],
            ndwi=idx["ndwi"],
            cloud_cover_pct=cloud,
            land_cover_class=ml_class,
            stress_index=idx["stress_index"],
            captured_at=captured_at,
        )
        db.add(obs)
        db.flush()
        ingested_ids.append(obs.id)

        if idx["stress_index"] >= 0.70 or idx["ndvi"] < 0.28:
            anomalies_flagged += 1
            db.add(
                Notification(
                    tenant_id=tenant_id,
                    title=f"Satellite Stress Alert: {field.name}",
                    message=f"NDVI dropped to {idx['ndvi']} (stress={idx['stress_index']}, class={ml_class}).",
                    severity="warning",
                )
            )

    db.commit()
    return {
        "field_id": field.id,
        "ingested_count": len(ingested_ids),
        "anomalies_flagged": anomalies_flagged,
        "observation_ids": ingested_ids,
    }


def compare_tenant_fields_health(db: Session, tenant_id: str) -> List[Dict[str, Any]]:
    """Compare latest satellite vegetation health across all tenant fields."""
    fields = db.query(Field).filter(Field.tenant_id == tenant_id).all()
    comparison: List[Dict[str, Any]] = []
    for fld in fields:
        latest = (
            db.query(SatelliteObservation)
            .filter(SatelliteObservation.tenant_id == tenant_id, SatelliteObservation.field_id == fld.id)
            .order_by(SatelliteObservation.captured_at.desc())
            .first()
        )
        comparison.append(
            {
                "field_id": fld.id,
                "field_name": fld.name,
                "area_hectares": fld.area_hectares,
                "current_crop": fld.current_crop,
                "latest_ndvi": latest.ndvi if latest else None,
                "latest_evi": latest.evi if latest else None,
                "stress_index": latest.stress_index if latest else None,
                "land_cover_class": latest.land_cover_class if latest else "unobserved",
            }
        )
    return sorted(comparison, key=lambda x: x["latest_ndvi"] if x["latest_ndvi"] is not None else -1.0, reverse=True)
