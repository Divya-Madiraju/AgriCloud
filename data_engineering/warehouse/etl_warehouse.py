"""ELT Star-Schema Loader & OLAP Aggregation Queries for Historical Agricultural Warehouse."""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Any, Dict, List

from sqlalchemy import func
from sqlalchemy.orm import Session

from backend.app.db.models.agriculture import Farm, Field, SoilSample
from backend.app.db.models.intelligence import SatelliteObservation, YieldPrediction
from backend.app.db.models.operations import WeatherObservation
from backend.app.db.models.supply_finance import FinancialTransaction
from backend.app.db.models.warehouse import DimCrop, DimFarm, DimField, FactAgriObservation


def run_warehouse_elt(db: Session, tenant_id: str) -> Dict[str, Any]:
    """Extract operational entities and load Star Schema (DimFarm, DimField, DimCrop, FactAgriObservation)."""
    now = datetime.now(timezone.utc)
    date_key = int(now.strftime("%Y%m%d"))

    farms = db.query(Farm).filter(Farm.tenant_id == tenant_id).all()
    fields = db.query(Field).filter(Field.tenant_id == tenant_id).all()
    farm_map = {f.id: f for f in farms}

    dims_upserted = 0
    for f in farms:
        existing = db.query(DimFarm).filter(DimFarm.tenant_id == tenant_id, DimFarm.source_farm_id == f.id).first()
        if not existing:
            db.add(
                DimFarm(
                    tenant_id=tenant_id,
                    source_farm_id=f.id,
                    name=f.name,
                    region=f.region,
                    climate_zone=f.climate_zone,
                    total_area_hectares=f.total_area_hectares,
                )
            )
            dims_upserted += 1

    for fld in fields:
        existing_f = db.query(DimField).filter(DimField.tenant_id == tenant_id, DimField.source_field_id == fld.id).first()
        if not existing_f:
            db.add(
                DimField(
                    tenant_id=tenant_id,
                    source_field_id=fld.id,
                    farm_id=fld.farm_id,
                    name=fld.name,
                    soil_type=fld.soil_type,
                    area_hectares=fld.area_hectares,
                )
            )
            dims_upserted += 1

        crop_label = fld.current_crop or "unassigned"
        if not db.query(DimCrop).filter(DimCrop.crop_name == crop_label).first():
            db.add(DimCrop(crop_name=crop_label))

    facts_loaded = 0
    for fld in fields:
        farm = farm_map.get(fld.farm_id)
        region = farm.region if farm else "global"

        soil = (
            db.query(SoilSample)
            .filter(SoilSample.tenant_id == tenant_id, SoilSample.field_id == fld.id)
            .order_by(SoilSample.sampled_at.desc())
            .first()
        )
        sat = (
            db.query(SatelliteObservation)
            .filter(SatelliteObservation.tenant_id == tenant_id, SatelliteObservation.field_id == fld.id)
            .order_by(SatelliteObservation.captured_at.desc())
            .first()
        )
        yp = (
            db.query(YieldPrediction)
            .filter(YieldPrediction.tenant_id == tenant_id, YieldPrediction.field_id == fld.id)
            .order_by(YieldPrediction.created_at.desc())
            .first()
        )
        wx = (
            db.query(WeatherObservation)
            .filter(WeatherObservation.tenant_id == tenant_id, WeatherObservation.region == region)
            .order_by(WeatherObservation.observed_at.desc())
            .first()
        )
        txs = (
            db.query(FinancialTransaction)
            .filter(FinancialTransaction.tenant_id == tenant_id, FinancialTransaction.farm_id == fld.farm_id)
            .all()
        )
        net_margin = sum(t.amount if t.tx_type == "income" else -t.amount for t in txs)

        fact = FactAgriObservation(
            tenant_id=tenant_id,
            date_key=date_key,
            farm_id=fld.farm_id,
            field_id=fld.id,
            region=region,
            crop_name=fld.current_crop or "unassigned",
            area_hectares=fld.area_hectares,
            soil_suitability_score=soil.suitability_score if soil else None,
            ndvi_mean=sat.ndvi if sat else None,
            predicted_yield_t_ha=yp.predicted_yield_t_ha if yp else None,
            rainfall_mm=wx.rainfall_mm if wx else 0.0,
            net_margin_usd=round(net_margin, 2),
        )
        db.add(fact)
        facts_loaded += 1

    db.commit()
    return {
        "date_key": date_key,
        "dimensions_upserted": dims_upserted,
        "facts_loaded": facts_loaded,
    }


def query_warehouse_olap(db: Session, tenant_id: str) -> Dict[str, Any]:
    """Run OLAP SQL aggregations grouped by region and crop across historical warehouse facts."""
    by_region_rows = (
        db.query(
            FactAgriObservation.region,
            func.count(FactAgriObservation.id),
            func.sum(FactAgriObservation.area_hectares),
            func.avg(FactAgriObservation.ndvi_mean),
            func.avg(FactAgriObservation.predicted_yield_t_ha),
            func.avg(FactAgriObservation.soil_suitability_score),
        )
        .filter(FactAgriObservation.tenant_id == tenant_id)
        .group_by(FactAgriObservation.region)
        .all()
    )

    by_crop_rows = (
        db.query(
            FactAgriObservation.crop_name,
            func.count(FactAgriObservation.id),
            func.avg(FactAgriObservation.predicted_yield_t_ha),
            func.avg(FactAgriObservation.ndvi_mean),
        )
        .filter(FactAgriObservation.tenant_id == tenant_id)
        .group_by(FactAgriObservation.crop_name)
        .all()
    )

    return {
        "total_fact_rows": db.query(FactAgriObservation).filter(FactAgriObservation.tenant_id == tenant_id).count(),
        "by_region": [
            {
                "region": r[0],
                "observations": int(r[1]),
                "total_area_ha": round(float(r[2] or 0.0), 2),
                "avg_ndvi": round(float(r[3]), 4) if r[3] is not None else None,
                "avg_yield_t_ha": round(float(r[4]), 2) if r[4] is not None else None,
                "avg_soil_score": round(float(r[5]), 2) if r[5] is not None else None,
            }
            for r in by_region_rows
        ],
        "by_crop": [
            {
                "crop_name": c[0],
                "observations": int(c[1]),
                "avg_yield_t_ha": round(float(c[2]), 2) if c[2] is not None else None,
                "avg_ndvi": round(float(c[3]), 4) if c[3] is not None else None,
            }
            for c in by_crop_rows
        ],
    }
