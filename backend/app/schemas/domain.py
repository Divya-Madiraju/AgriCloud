"""Operational, Intelligence, Supply Chain, Finance, IoT, Data, and MLOps Schemas."""

from __future__ import annotations

from datetime import date, datetime
from typing import Any, Dict, List, Optional

from pydantic import BaseModel, Field

from backend.app.schemas.common import OrmBase


class WeatherIngestRequest(BaseModel):
    farm_id: Optional[str] = None
    region: str
    temperature_c: float = Field(ge=-50.0, le=65.0)
    humidity_pct: float = Field(ge=0.0, le=100.0)
    rainfall_mm: float = Field(default=0.0, ge=0.0, le=1000.0)
    wind_speed_kmh: float = Field(default=8.0, ge=0.0, le=300.0)
    solar_radiation_mj: float = Field(default=18.5, ge=0.0, le=45.0)
    provider: str = "open-meteo"


class WeatherOut(OrmBase):
    id: str
    farm_id: Optional[str]
    region: str
    temperature_c: float
    humidity_pct: float
    rainfall_mm: float
    wind_speed_kmh: float
    solar_radiation_mj: float
    risk_level: str
    risk_type: str
    provider: str
    observed_at: datetime


class PestCreateRequest(BaseModel):
    field_id: str
    crop_name: str
    pest_species: Optional[str] = None
    trap_count: int = Field(default=5, ge=0, le=10000)
    leaf_damage_pct: float = Field(default=12.0, ge=0.0, le=100.0)
    humidity_pct: float = Field(default=72.0, ge=0.0, le=100.0)


class PestOut(OrmBase):
    id: str
    field_id: str
    crop_name: str
    pest_species: str
    trap_count: int
    infestation_level: str
    confidence: float
    ipm_recommendation: str
    observed_at: datetime


class DiseaseOut(OrmBase):
    id: str
    field_id: str
    crop_name: str
    image_filename: str
    predicted_disease: str
    confidence: float
    severity: str
    treatment_plan: str
    visual_features: Dict[str, Any]
    model_version: str
    created_at: datetime


class IrrigationPlanRequest(BaseModel):
    field_id: str
    crop_name: str = "wheat"
    temperature_c: float = Field(default=28.0, ge=-10.0, le=55.0)
    humidity_pct: float = Field(default=55.0, ge=5.0, le=100.0)
    wind_speed_kmh: float = Field(default=10.0, ge=0.0, le=150.0)
    soil_moisture_pct: float = Field(default=24.0, ge=0.0, le=100.0)
    rainfall_forecast_mm: float = Field(default=2.0, ge=0.0, le=500.0)
    method: str = "drip"


class IrrigationOut(OrmBase):
    id: str
    field_id: str
    crop_name: str
    et0_mm_day: float
    recommended_water_mm: float
    duration_minutes: int
    method: str
    scheduled_for: datetime
    executed: bool
    rationale: str


class FertilizerPlanRequest(BaseModel):
    field_id: str
    crop_name: str
    target_yield_t_ha: float = Field(default=5.0, gt=0.1, le=150.0)
    application_stage: str = "basal"


class FertilizerOut(OrmBase):
    id: str
    field_id: str
    crop_name: str
    nitrogen_kg_ha: float
    phosphorus_kg_ha: float
    potassium_kg_ha: float
    product_blend: str
    application_stage: str
    rationale: str
    created_at: datetime


class SatelliteIngestRequest(BaseModel):
    field_id: str
    provider: str = "sentinel-2"
    red_band: float = Field(default=0.08, ge=0.0, le=1.0)
    nir_band: float = Field(default=0.48, ge=0.0, le=1.0)
    blue_band: float = Field(default=0.05, ge=0.0, le=1.0)
    swir_band: float = Field(default=0.22, ge=0.0, le=1.0)
    cloud_cover_pct: float = Field(default=4.0, ge=0.0, le=100.0)


class SatelliteSceneItem(BaseModel):
    provider: str = "sentinel-2"
    red_band: float = Field(default=0.08, ge=0.0, le=1.0)
    nir_band: float = Field(default=0.48, ge=0.0, le=1.0)
    blue_band: float = Field(default=0.05, ge=0.0, le=1.0)
    swir_band: float = Field(default=0.22, ge=0.0, le=1.0)
    cloud_cover_pct: float = Field(default=5.0, ge=0.0, le=100.0)
    captured_at: Optional[datetime] = None


class SatelliteOut(OrmBase):
    id: str
    field_id: str
    provider: str
    ndvi: float
    evi: float
    ndwi: float
    cloud_cover_pct: float
    land_cover_class: str
    stress_index: float
    captured_at: datetime


class YieldPredictRequest(BaseModel):
    field_id: str
    crop_name: str
    rainfall_mm: float = Field(default=620.0, ge=0.0, le=4000.0)
    avg_temp_c: float = Field(default=24.0, ge=-5.0, le=50.0)
    ndvi_mean: float = Field(default=0.68, ge=-1.0, le=1.0)


class YieldPredictionOut(OrmBase):
    id: str
    field_id: str
    crop_name: str
    predicted_yield_t_ha: float
    confidence_low_t_ha: float
    confidence_high_t_ha: float
    estimated_harvest_days: int
    feature_attributions: Dict[str, Any]
    model_version: str
    created_at: datetime


class HarvestCreateRequest(BaseModel):
    field_id: str
    crop_name: str
    planned_date: date
    crew_assigned: str = "Harvest Team 1"
    quality_grade: str = "Grade A"


class HarvestOut(OrmBase):
    id: str
    field_id: str
    crop_name: str
    planned_date: date
    actual_date: Optional[date]
    actual_yield_tonnes: Optional[float]
    quality_grade: str
    crew_assigned: str
    status: str


class MarketPriceCreate(BaseModel):
    commodity: str
    market_hub: str
    region: str
    price_per_tonne: float = Field(gt=0.0)
    currency: str = "USD"
    demand_index: float = Field(default=1.0, ge=0.1, le=5.0)


class MarketPriceOut(OrmBase):
    id: str
    commodity: str
    market_hub: str
    region: str
    price_per_tonne: float
    currency: str
    demand_index: float
    recorded_at: datetime


class SupplierCreate(BaseModel):
    name: str
    category: str
    region: str
    contact_email: str


class InventoryCreate(BaseModel):
    supplier_id: Optional[str] = None
    sku: str
    name: str
    category: str
    quantity: float = Field(ge=0.0)
    unit: str = "kg"
    unit_price: float = Field(gt=0.0)
    reorder_threshold: float = Field(default=20.0, ge=0.0)


class OrderCreate(BaseModel):
    supplier_id: Optional[str] = None
    item_name: str
    quantity: float = Field(gt=0.0)
    total_amount: float = Field(gt=0.0)
    expected_delivery: Optional[date] = None


class EquipmentCreate(BaseModel):
    farm_id: Optional[str] = None
    name: str
    equipment_type: str
    hours_operated: float = Field(default=0.0, ge=0.0)


class FinanceTxCreate(BaseModel):
    farm_id: Optional[str] = None
    tx_type: str = Field(pattern="^(income|expense)$")
    category: str
    amount: float = Field(gt=0.0)
    currency: str = "USD"
    description: str = ""


class InsuranceCreate(BaseModel):
    farm_id: str
    provider: str
    coverage_type: str
    coverage_amount: float = Field(gt=0.0)


class IoTDeviceCreate(BaseModel):
    field_id: str
    device_uid: str
    device_type: str
    firmware_version: str = "1.2.0"


class SensorReadingCreate(BaseModel):
    device_id: str
    metric_name: str
    metric_value: float
    unit: str


class AssistantQueryRequest(BaseModel):
    question: str = Field(min_length=3, max_length=2000)
    field_id: Optional[str] = None


class ExperimentCreate(BaseModel):
    title: str
    hypothesis: str
    crop_name: str
    parameters: Dict[str, Any] = Field(default_factory=dict)
