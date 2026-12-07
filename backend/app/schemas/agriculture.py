"""Agriculture Domain Schemas: Farmers, Farms, Fields, Crop Cycles, Soil, Crop Recommendation."""

from __future__ import annotations

from datetime import date, datetime
from typing import Any, Dict, List, Optional

from pydantic import BaseModel, Field

from backend.app.schemas.common import OrmBase


class FarmerCreate(BaseModel):
    full_name: str = Field(min_length=2, max_length=150)
    phone: str = Field(default="", max_length=40)
    region: str = Field(min_length=2, max_length=100)
    district: str = Field(default="", max_length=100)
    experience_years: int = Field(default=1, ge=0, le=90)
    preferred_language: str = Field(default="en", max_length=16)
    cooperative_name: Optional[str] = None


class FarmerOut(OrmBase):
    id: str
    tenant_id: str
    full_name: str
    phone: str
    region: str
    district: str
    experience_years: int
    preferred_language: str
    cooperative_name: Optional[str]
    kyc_verified: bool
    created_at: datetime


class FarmCreate(BaseModel):
    name: str = Field(min_length=2, max_length=150)
    farmer_id: Optional[str] = None
    region: str = Field(min_length=2, max_length=100)
    country: str = Field(default="India", max_length=80)
    climate_zone: str = Field(default="tropical_subhumid", max_length=80)
    total_area_hectares: float = Field(gt=0, le=500000)
    latitude: float = Field(ge=-90.0, le=90.0)
    longitude: float = Field(ge=-180.0, le=180.0)
    elevation_m: float = Field(default=120.0, ge=-100.0, le=6000.0)
    irrigation_source: str = Field(default="drip_canal", max_length=64)
    organic_certified: bool = False


class FarmOut(OrmBase):
    id: str
    tenant_id: str
    owner_user_id: str
    farmer_id: Optional[str]
    name: str
    region: str
    country: str
    climate_zone: str
    total_area_hectares: float
    latitude: float
    longitude: float
    elevation_m: float
    irrigation_source: str
    organic_certified: bool
    created_at: datetime


class FieldCreate(BaseModel):
    farm_id: str
    name: str = Field(min_length=1, max_length=120)
    soil_type: str = Field(default="loamy", max_length=64)
    slope_degrees: float = Field(default=1.5, ge=0.0, le=60.0)
    drainage_class: str = Field(default="well_drained", max_length=48)
    boundary_geojson: Dict[str, Any]
    area_hectares: Optional[float] = Field(default=None, gt=0)
    current_crop: Optional[str] = None


class FieldOut(OrmBase):
    id: str
    tenant_id: str
    farm_id: str
    name: str
    area_hectares: float
    soil_type: str
    slope_degrees: float
    drainage_class: str
    boundary_geojson: Dict[str, Any]
    centroid_lat: float
    centroid_lon: float
    current_crop: Optional[str]
    created_at: datetime


class CropCycleCreate(BaseModel):
    field_id: str
    crop_name: str = Field(min_length=2, max_length=80)
    variety: str = Field(default="standard", max_length=80)
    season: str = Field(default="kharif", max_length=40)
    sowing_date: date
    expected_harvest_date: Optional[date] = None
    growth_stage: str = Field(default="vegetative", max_length=48)


class CropCycleOut(OrmBase):
    id: str
    tenant_id: str
    field_id: str
    crop_name: str
    variety: str
    season: str
    sowing_date: date
    expected_harvest_date: Optional[date]
    growth_stage: str
    status: str


class SoilSampleCreate(BaseModel):
    field_id: str
    nitrogen_n: float = Field(ge=0.0, le=500.0)
    phosphorus_p: float = Field(ge=0.0, le=500.0)
    potassium_k: float = Field(ge=0.0, le=600.0)
    ph: float = Field(ge=2.5, le=10.5)
    organic_carbon_pct: float = Field(default=0.75, ge=0.0, le=15.0)
    electrical_conductivity: float = Field(default=0.45, ge=0.0, le=20.0)
    moisture_pct: float = Field(default=28.0, ge=0.0, le=100.0)
    soil_texture: str = Field(default="loamy", max_length=48)
    data_source: str = Field(default="lab_upload", max_length=48)


class SoilSampleOut(OrmBase):
    id: str
    tenant_id: str
    field_id: str
    nitrogen_n: float
    phosphorus_p: float
    potassium_k: float
    ph: float
    organic_carbon_pct: float
    electrical_conductivity: float
    moisture_pct: float
    soil_texture: str
    fertility_class: Optional[str]
    suitability_score: Optional[float]
    data_source: str
    quality_score: float
    sampled_at: datetime


class CropRecommendationRequest(BaseModel):
    field_id: Optional[str] = None
    nitrogen_n: Optional[float] = Field(default=None, ge=0, le=500)
    phosphorus_p: Optional[float] = Field(default=None, ge=0, le=500)
    potassium_k: Optional[float] = Field(default=None, ge=0, le=600)
    ph: Optional[float] = Field(default=None, ge=2.5, le=10.5)
    temperature_c: float = Field(default=25.0, ge=-10.0, le=55.0)
    humidity_pct: float = Field(default=70.0, ge=5.0, le=100.0)
    rainfall_mm: float = Field(default=140.0, ge=0.0, le=3000.0)
    top_k: int = Field(default=3, ge=1, le=10)


class CropCandidate(BaseModel):
    crop: str
    confidence: float
    suitability_notes: str


class CropRecommendationResponse(BaseModel):
    recommended_crop: str
    confidence: float
    candidates: List[CropCandidate]
    feature_importance: Dict[str, float]
    model_version: str
    dataset_provenance: str
