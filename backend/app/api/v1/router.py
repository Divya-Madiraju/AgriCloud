"""Root API v1 Router aggregating all 30 AgriCloud platform modules."""

from __future__ import annotations

from fastapi import APIRouter

from backend.app.api.v1 import (
    ai_assistant,
    auth,
    crops,
    data_mlops,
    data_platform,
    disease_pest,
    enterprise_analytics,
    farmers,
    farms,
    finance_ins,
    integrations,
    iot,
    irrigation_fert,
    market,
    research_admin,
    satellite_geo,
    soil,
    supply_equip,
    weather,
    yield_harvest,
)

api_v1_router = APIRouter()
api_v1_router.include_router(auth.router)
api_v1_router.include_router(farmers.router)
api_v1_router.include_router(farms.router)
api_v1_router.include_router(soil.router)
api_v1_router.include_router(crops.router)
api_v1_router.include_router(weather.router)
api_v1_router.include_router(disease_pest.router)
api_v1_router.include_router(irrigation_fert.router)
api_v1_router.include_router(satellite_geo.router)
api_v1_router.include_router(yield_harvest.router)
api_v1_router.include_router(market.router)
api_v1_router.include_router(supply_equip.router)
api_v1_router.include_router(finance_ins.router)
api_v1_router.include_router(ai_assistant.router)
api_v1_router.include_router(iot.router)
api_v1_router.include_router(data_mlops.router)
api_v1_router.include_router(data_platform.router)
api_v1_router.include_router(integrations.router)
api_v1_router.include_router(enterprise_analytics.router)
api_v1_router.include_router(research_admin.router)
