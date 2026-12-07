"""Enterprise Agriculture Intelligence Router: Portfolio, Multi-Farm, Profitability, Supply & Weather Risk."""

from __future__ import annotations

from typing import Any, Dict, List

from fastapi import APIRouter, Body, Depends
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from backend.app.api.deps import get_current_user
from backend.app.core.cache import GLOBAL_CACHE
from backend.app.db.models.iam import User
from backend.app.db.session import get_db
from backend.app.services.portfolio_service import (
    compare_farms_performance,
    compute_farm_portfolio_analytics,
    compute_supply_chain_optimization,
    compute_weather_risk_summary,
    forecast_crop_profitability_portfolio,
)

router = APIRouter(prefix="/enterprise", tags=["Enterprise Agriculture Intelligence"])


class ProfitabilityForecastRequest(BaseModel):
    area_hectares: float = Field(default=25.0, gt=0, le=500000)
    ndvi_mean: float = Field(default=0.68, ge=-1.0, le=1.0)
    rainfall_mm: float = Field(default=680.0, ge=0.0, le=4000.0)
    avg_temp_c: float = Field(default=24.0, ge=-10.0, le=50.0)
    nitrogen_n: float = Field(default=85.0, ge=0.0, le=500.0)
    ph: float = Field(default=6.5, ge=2.5, le=10.5)


@router.get("/portfolio")
def get_enterprise_portfolio(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> Dict[str, Any]:
    return GLOBAL_CACHE.get_or_set(
        f"ent:portfolio:{current_user.tenant_id}",
        lambda: compute_farm_portfolio_analytics(db=db, tenant_id=current_user.tenant_id),
        ttl_seconds=30,
    )


@router.get("/farms/compare")
def compare_tenant_farms(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> List[Dict[str, Any]]:
    return GLOBAL_CACHE.get_or_set(
        f"ent:compare:{current_user.tenant_id}",
        lambda: compare_farms_performance(db=db, tenant_id=current_user.tenant_id),
        ttl_seconds=30,
    )


@router.post("/profitability-forecast")
def forecast_enterprise_profitability(
    payload: ProfitabilityForecastRequest = Body(default_factory=ProfitabilityForecastRequest),
    _current_user: User = Depends(get_current_user),
) -> Dict[str, Any]:
    return forecast_crop_profitability_portfolio(**payload.model_dump())


@router.get("/supply-optimization")
def get_supply_chain_optimization(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> Dict[str, Any]:
    return compute_supply_chain_optimization(db=db, tenant_id=current_user.tenant_id)


@router.get("/weather-risk-summary")
def get_weather_risk_analytics(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> Dict[str, Any]:
    return compute_weather_risk_summary(db=db, tenant_id=current_user.tenant_id)


@router.get("/predictive-report")
def get_enterprise_predictive_report(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> Dict[str, Any]:
    """Unified executive predictive intelligence brief combining portfolio, supply, and weather risk."""
    portfolio = compute_farm_portfolio_analytics(db=db, tenant_id=current_user.tenant_id)
    farms = compare_farms_performance(db=db, tenant_id=current_user.tenant_id)
    supply = compute_supply_chain_optimization(db=db, tenant_id=current_user.tenant_id)
    weather = compute_weather_risk_summary(db=db, tenant_id=current_user.tenant_id)
    profitability = forecast_crop_profitability_portfolio(area_hectares=max(1.0, portfolio["total_area_hectares"] or 10.0))
    return {
        "tenant_id": current_user.tenant_id,
        "portfolio": portfolio,
        "top_performing_farm": farms[0] if farms else None,
        "profitability_outlook": profitability["recommended_most_profitable_crop"],
        "supply_optimization": supply,
        "weather_risk": weather,
    }
