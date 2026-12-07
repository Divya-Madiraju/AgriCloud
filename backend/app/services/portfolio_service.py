"""Enterprise Agriculture Intelligence: Portfolio Analytics, Profitability, Supply Chain & Weather Risk."""

from __future__ import annotations

from collections import Counter
from typing import Any, Dict, List

from sqlalchemy.orm import Session

from backend.app.db.models.agriculture import Farm, Field, SoilSample
from backend.app.db.models.intelligence import SatelliteObservation, YieldPrediction
from backend.app.db.models.operations import FertilizerRecord, IrrigationSchedule, WeatherObservation
from backend.app.db.models.supply_finance import (
    EquipmentAsset,
    FinancialTransaction,
    InventoryItem,
    Supplier,
    SupplyOrder,
)
from ml.pipelines.market_finance import get_market_model, predict_farm_profitability
from ml.pipelines.yield_weather import get_yield_models

CROP_INPUT_COST_USD_HA = {
    "wheat": 480.0,
    "rice": 620.0,
    "maize": 510.0,
    "soybean": 440.0,
    "cotton": 720.0,
}


def _latest_sat_map(db: Session, tenant_id: str) -> Dict[str, SatelliteObservation]:
    rows = (
        db.query(SatelliteObservation)
        .filter(SatelliteObservation.tenant_id == tenant_id)
        .order_by(SatelliteObservation.captured_at.desc())
        .all()
    )
    out: Dict[str, SatelliteObservation] = {}
    for row in rows:
        if row.field_id not in out:
            out[row.field_id] = row
    return out


def _latest_soil_map(db: Session, tenant_id: str) -> Dict[str, SoilSample]:
    rows = (
        db.query(SoilSample)
        .filter(SoilSample.tenant_id == tenant_id)
        .order_by(SoilSample.sampled_at.desc())
        .all()
    )
    out: Dict[str, SoilSample] = {}
    for row in rows:
        if row.field_id not in out:
            out[row.field_id] = row
    return out


def _latest_yield_map(db: Session, tenant_id: str) -> Dict[str, YieldPrediction]:
    rows = (
        db.query(YieldPrediction)
        .filter(YieldPrediction.tenant_id == tenant_id)
        .order_by(YieldPrediction.created_at.desc())
        .all()
    )
    out: Dict[str, YieldPrediction] = {}
    for row in rows:
        if row.field_id not in out:
            out[row.field_id] = row
    return out


def compute_farm_portfolio_analytics(db: Session, tenant_id: str) -> Dict[str, Any]:
    """Aggregate multi-farm area, NDVI, soil suitability, yield, and financial ROI using O(1) bulk SQL queries."""
    farms = db.query(Farm).filter(Farm.tenant_id == tenant_id).all()
    fields = db.query(Field).filter(Field.tenant_id == tenant_id).all()
    txs = db.query(FinancialTransaction).filter(FinancialTransaction.tenant_id == tenant_id).all()
    equipment = db.query(EquipmentAsset).filter(EquipmentAsset.tenant_id == tenant_id).all()
    irr_count = db.query(IrrigationSchedule).filter(IrrigationSchedule.tenant_id == tenant_id).count()
    fert_count = db.query(FertilizerRecord).filter(FertilizerRecord.tenant_id == tenant_id).count()

    total_area_ha = round(sum(f.total_area_hectares for f in farms), 2)
    mapped_area_ha = round(sum(fld.area_hectares for fld in fields), 2)
    income = sum(t.amount for t in txs if t.tx_type == "income")
    expense = sum(t.amount for t in txs if t.tx_type == "expense")
    net_margin = income - expense
    roi_pct = round((net_margin / expense * 100.0), 2) if expense > 0 else 0.0

    sat_map = _latest_sat_map(db, tenant_id)
    soil_map = _latest_soil_map(db, tenant_id)

    ndvi_values = [sat_map[fld.id].ndvi for fld in fields if fld.id in sat_map]
    soil_scores = [
        soil_map[fld.id].suitability_score
        for fld in fields
        if fld.id in soil_map and soil_map[fld.id].suitability_score is not None
    ]

    return {
        "farm_count": len(farms),
        "field_count": len(fields),
        "total_area_hectares": total_area_ha,
        "mapped_field_hectares": mapped_area_ha,
        "mean_ndvi": round(sum(ndvi_values) / len(ndvi_values), 4) if ndvi_values else None,
        "mean_soil_suitability": round(sum(soil_scores) / len(soil_scores), 2) if soil_scores else None,
        "financials": {
            "total_income_usd": round(income, 2),
            "total_expense_usd": round(expense, 2),
            "net_margin_usd": round(net_margin, 2),
            "portfolio_roi_pct": roi_pct,
        },
        "resource_efficiency": {
            "irrigation_schedules": irr_count,
            "fertilizer_plans": fert_count,
            "equipment_assets": len(equipment),
            "operational_equipment": sum(1 for e in equipment if e.status == "operational"),
        },
    }


def compare_farms_performance(db: Session, tenant_id: str) -> List[Dict[str, Any]]:
    """Rank tenant farms across soil suitability, vegetation NDVI, yield, and net margin without N+1 queries."""
    farms = db.query(Farm).filter(Farm.tenant_id == tenant_id).all()
    if not farms:
        return []

    fields = db.query(Field).filter(Field.tenant_id == tenant_id).all()
    sat_map = _latest_sat_map(db, tenant_id)
    soil_map = _latest_soil_map(db, tenant_id)
    yield_map = _latest_yield_map(db, tenant_id)
    txs = db.query(FinancialTransaction).filter(FinancialTransaction.tenant_id == tenant_id).all()

    fields_by_farm: Dict[str, List[Field]] = {}
    for fld in fields:
        fields_by_farm.setdefault(fld.farm_id, []).append(fld)

    margin_by_farm: Dict[str, float] = {}
    for t in txs:
        if t.farm_id:
            margin_by_farm[t.farm_id] = margin_by_farm.get(t.farm_id, 0.0) + (
                t.amount if t.tx_type == "income" else -t.amount
            )

    ranked: List[Dict[str, Any]] = []
    for farm in farms:
        flds = fields_by_farm.get(farm.id, [])
        ndvis = [sat_map[f.id].ndvi for f in flds if f.id in sat_map]
        soils = [
            soil_map[f.id].suitability_score
            for f in flds
            if f.id in soil_map and soil_map[f.id].suitability_score is not None
        ]
        yields = [yield_map[f.id].predicted_yield_t_ha for f in flds if f.id in yield_map]
        net_margin = margin_by_farm.get(farm.id, 0.0)

        mean_ndvi = round(sum(ndvis) / len(ndvis), 4) if ndvis else 0.5
        mean_soil = round(sum(soils) / len(soils), 2) if soils else 50.0
        mean_yield = round(sum(yields) / len(yields), 2) if yields else 3.5
        composite_score = round(0.4 * (mean_ndvi * 100.0) + 0.35 * mean_soil + 0.25 * min(100.0, mean_yield * 12.0), 2)

        ranked.append(
            {
                "farm_id": farm.id,
                "farm_name": farm.name,
                "region": farm.region,
                "area_hectares": farm.total_area_hectares,
                "field_count": len(flds),
                "mean_ndvi": mean_ndvi if ndvis else None,
                "mean_soil_suitability": mean_soil if soils else None,
                "mean_predicted_yield_t_ha": mean_yield if yields else None,
                "net_margin_usd": round(net_margin, 2),
                "performance_score": composite_score,
            }
        )

    return sorted(ranked, key=lambda x: x["performance_score"], reverse=True)


def forecast_crop_profitability_portfolio(
    area_hectares: float,
    ndvi_mean: float = 0.68,
    rainfall_mm: float = 680.0,
    avg_temp_c: float = 24.0,
    nitrogen_n: float = 85.0,
    ph: float = 6.5,
) -> Dict[str, Any]:
    """Combine ML Yield Forecasting + Market Price Forecasting to rank crop profitability."""
    yield_model = get_yield_models()
    market_model = get_market_model()
    yield_pred = yield_model.predict(
        ndvi_mean=ndvi_mean,
        rainfall_mm=rainfall_mm,
        avg_temp_c=avg_temp_c,
        nitrogen_n=nitrogen_n,
        ph=ph,
    )
    expected_yield = yield_pred["predicted_yield_t_ha"]

    scenarios: List[Dict[str, Any]] = []
    for crop, cost_ha in CROP_INPUT_COST_USD_HA.items():
        fc = market_model.forecast(commodity=crop, horizon_days=14)
        avg_price = sum(p["predicted_price_usd"] for p in fc["forecast"]) / len(fc["forecast"])
        prof = predict_farm_profitability(
            area_hectares=area_hectares,
            expected_yield_t_ha=expected_yield,
            price_per_tonne=avg_price,
            input_cost_per_ha=cost_ha,
        )
        scenarios.append(
            {
                "crop": crop,
                "expected_yield_t_ha": expected_yield,
                "forecast_price_usd_t": round(avg_price, 2),
                "input_cost_usd_ha": cost_ha,
                **prof,
            }
        )

    scenarios.sort(key=lambda s: s["net_profit_usd"], reverse=True)
    return {
        "area_hectares": area_hectares,
        "recommended_most_profitable_crop": scenarios[0]["crop"],
        "scenarios": scenarios,
    }


def compute_supply_chain_optimization(db: Session, tenant_id: str) -> Dict[str, Any]:
    """Forecast inventory depletion risk, reorder quantities, and supplier fulfillment metrics."""
    items = db.query(InventoryItem).filter(InventoryItem.tenant_id == tenant_id).all()
    orders = db.query(SupplyOrder).filter(SupplyOrder.tenant_id == tenant_id).all()
    suppliers = db.query(Supplier).filter(Supplier.tenant_id == tenant_id).all()

    reorder_recommendations: List[Dict[str, Any]] = []
    total_inventory_value = 0.0
    for item in items:
        total_inventory_value += item.quantity * item.unit_price
        # Conservative daily burn estimate scaled to reorder threshold
        daily_burn = max(0.5, item.reorder_threshold / 14.0)
        days_of_cover = round(item.quantity / daily_burn, 1)
        needs_reorder = item.quantity <= item.reorder_threshold or days_of_cover <= 14.0
        suggested_qty = round(max(0.0, (item.reorder_threshold * 3.0) - item.quantity), 1) if needs_reorder else 0.0
        if needs_reorder:
            reorder_recommendations.append(
                {
                    "sku": item.sku,
                    "name": item.name,
                    "current_quantity": item.quantity,
                    "reorder_threshold": item.reorder_threshold,
                    "days_of_cover": days_of_cover,
                    "suggested_order_qty": suggested_qty,
                    "estimated_cost_usd": round(suggested_qty * item.unit_price, 2),
                }
            )

    pending_orders = [o for o in orders if o.status == "pending"]
    return {
        "supplier_count": len(suppliers),
        "inventory_sku_count": len(items),
        "total_inventory_value_usd": round(total_inventory_value, 2),
        "low_stock_sku_count": len(reorder_recommendations),
        "pending_orders_count": len(pending_orders),
        "pending_order_spend_usd": round(sum(o.total_amount for o in pending_orders), 2),
        "reorder_recommendations": reorder_recommendations,
    }


def compute_weather_risk_summary(db: Session, tenant_id: str) -> Dict[str, Any]:
    """Aggregate regional weather risk distribution and high-severity exposure."""
    obs = db.query(WeatherObservation).filter(WeatherObservation.tenant_id == tenant_id).all()
    if not obs:
        return {
            "observation_count": 0,
            "high_risk_events": 0,
            "risk_distribution": {},
            "regional_summary": [],
        }

    risk_counts = Counter(o.risk_type for o in obs)
    by_region: Dict[str, List[WeatherObservation]] = {}
    for o in obs:
        by_region.setdefault(o.region, []).append(o)

    regional_summary = []
    for region, items in sorted(by_region.items()):
        regional_summary.append(
            {
                "region": region,
                "observations": len(items),
                "avg_temp_c": round(sum(i.temperature_c for i in items) / len(items), 1),
                "total_rainfall_mm": round(sum(i.rainfall_mm for i in items), 1),
                "high_risk_count": sum(1 for i in items if i.risk_level == "high"),
            }
        )

    return {
        "observation_count": len(obs),
        "high_risk_events": sum(1 for o in obs if o.risk_level == "high"),
        "risk_distribution": dict(risk_counts),
        "regional_summary": regional_summary,
    }
