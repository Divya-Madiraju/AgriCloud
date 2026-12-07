"""Core Agricultural Domain ORM Models: Farmers, Farms, Fields, Crops, Soil."""

from __future__ import annotations

from datetime import date, datetime
from typing import List, Optional

from sqlalchemy import JSON, Boolean, Date, DateTime, Float, ForeignKey, Index, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from backend.app.db.base import Base, TenantMixin, TimestampMixin, new_uuid, utcnow


class FarmerProfile(Base, TimestampMixin, TenantMixin):
    __tablename__ = "farmer_profiles"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_uuid)
    user_id: Mapped[Optional[str]] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL"), nullable=True, index=True
    )
    full_name: Mapped[str] = mapped_column(String(150), nullable=False)
    phone: Mapped[str] = mapped_column(String(40), default="", nullable=False)
    region: Mapped[str] = mapped_column(String(100), nullable=False, index=True)
    district: Mapped[str] = mapped_column(String(100), default="", nullable=False)
    experience_years: Mapped[int] = mapped_column(Integer, default=1, nullable=False)
    preferred_language: Mapped[str] = mapped_column(String(16), default="en", nullable=False)
    cooperative_name: Mapped[Optional[str]] = mapped_column(String(150), nullable=True)
    kyc_verified: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)

    farms: Mapped[List["Farm"]] = relationship(back_populates="farmer")


class Farm(Base, TimestampMixin, TenantMixin):
    __tablename__ = "farms"
    __table_args__ = (Index("ix_farms_tenant_region", "tenant_id", "region"),)

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_uuid)
    owner_user_id: Mapped[str] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True
    )
    farmer_id: Mapped[Optional[str]] = mapped_column(
        ForeignKey("farmer_profiles.id", ondelete="SET NULL"), nullable=True
    )
    name: Mapped[str] = mapped_column(String(150), nullable=False)
    region: Mapped[str] = mapped_column(String(100), nullable=False)
    country: Mapped[str] = mapped_column(String(80), default="India", nullable=False)
    climate_zone: Mapped[str] = mapped_column(String(80), default="tropical_subhumid", nullable=False)
    total_area_hectares: Mapped[float] = mapped_column(Float, nullable=False)
    latitude: Mapped[float] = mapped_column(Float, nullable=False)
    longitude: Mapped[float] = mapped_column(Float, nullable=False)
    elevation_m: Mapped[float] = mapped_column(Float, default=120.0, nullable=False)
    irrigation_source: Mapped[str] = mapped_column(String(64), default="drip_canal", nullable=False)
    organic_certified: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)

    farmer: Mapped[Optional["FarmerProfile"]] = relationship(back_populates="farms")
    fields: Mapped[List["Field"]] = relationship(back_populates="farm", cascade="all, delete-orphan")


class Field(Base, TimestampMixin, TenantMixin):
    __tablename__ = "fields"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_uuid)
    farm_id: Mapped[str] = mapped_column(
        ForeignKey("farms.id", ondelete="CASCADE"), nullable=False, index=True
    )
    name: Mapped[str] = mapped_column(String(120), nullable=False)
    area_hectares: Mapped[float] = mapped_column(Float, nullable=False)
    soil_type: Mapped[str] = mapped_column(String(64), default="loamy", nullable=False)
    slope_degrees: Mapped[float] = mapped_column(Float, default=1.5, nullable=False)
    drainage_class: Mapped[str] = mapped_column(String(48), default="well_drained", nullable=False)
    boundary_geojson: Mapped[dict] = mapped_column(JSON, nullable=False)
    centroid_lat: Mapped[float] = mapped_column(Float, nullable=False)
    centroid_lon: Mapped[float] = mapped_column(Float, nullable=False)
    current_crop: Mapped[Optional[str]] = mapped_column(String(80), nullable=True)

    farm: Mapped["Farm"] = relationship(back_populates="fields")
    soil_samples: Mapped[List["SoilSample"]] = relationship(
        back_populates="field", cascade="all, delete-orphan"
    )
    crop_cycles: Mapped[List["CropCycle"]] = relationship(
        back_populates="field", cascade="all, delete-orphan"
    )


class CropCatalog(Base, TimestampMixin):
    __tablename__ = "crop_catalog"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_uuid)
    name: Mapped[str] = mapped_column(String(80), unique=True, nullable=False, index=True)
    scientific_name: Mapped[str] = mapped_column(String(120), nullable=False)
    category: Mapped[str] = mapped_column(String(64), nullable=False)
    optimal_ph_min: Mapped[float] = mapped_column(Float, nullable=False)
    optimal_ph_max: Mapped[float] = mapped_column(Float, nullable=False)
    optimal_temp_min: Mapped[float] = mapped_column(Float, nullable=False)
    optimal_temp_max: Mapped[float] = mapped_column(Float, nullable=False)
    water_requirement_mm: Mapped[float] = mapped_column(Float, nullable=False)
    growing_days: Mapped[int] = mapped_column(Integer, nullable=False)
    base_yield_t_ha: Mapped[float] = mapped_column(Float, nullable=False)
    regions: Mapped[list] = mapped_column(JSON, default=list, nullable=False)
    notes: Mapped[str] = mapped_column(Text, default="", nullable=False)


class CropCycle(Base, TimestampMixin, TenantMixin):
    __tablename__ = "crop_cycles"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_uuid)
    field_id: Mapped[str] = mapped_column(
        ForeignKey("fields.id", ondelete="CASCADE"), nullable=False, index=True
    )
    crop_name: Mapped[str] = mapped_column(String(80), nullable=False, index=True)
    variety: Mapped[str] = mapped_column(String(80), default="standard", nullable=False)
    season: Mapped[str] = mapped_column(String(40), default="kharif", nullable=False)
    sowing_date: Mapped[date] = mapped_column(Date, nullable=False)
    expected_harvest_date: Mapped[Optional[date]] = mapped_column(Date, nullable=True)
    actual_harvest_date: Mapped[Optional[date]] = mapped_column(Date, nullable=True)
    growth_stage: Mapped[str] = mapped_column(String(48), default="vegetative", nullable=False)
    status: Mapped[str] = mapped_column(String(32), default="active", nullable=False)

    field: Mapped["Field"] = relationship(back_populates="crop_cycles")


class SoilSample(Base, TimestampMixin, TenantMixin):
    __tablename__ = "soil_samples"
    __table_args__ = (
        Index("ix_soil_field_sampled", "field_id", "sampled_at"),
        Index("ix_soil_tenant_field_sampled", "tenant_id", "field_id", "sampled_at"),
    )

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_uuid)
    field_id: Mapped[str] = mapped_column(
        ForeignKey("fields.id", ondelete="CASCADE"), nullable=False, index=True
    )
    nitrogen_n: Mapped[float] = mapped_column(Float, nullable=False)
    phosphorus_p: Mapped[float] = mapped_column(Float, nullable=False)
    potassium_k: Mapped[float] = mapped_column(Float, nullable=False)
    ph: Mapped[float] = mapped_column(Float, nullable=False)
    organic_carbon_pct: Mapped[float] = mapped_column(Float, default=0.75, nullable=False)
    electrical_conductivity: Mapped[float] = mapped_column(Float, default=0.45, nullable=False)
    moisture_pct: Mapped[float] = mapped_column(Float, default=28.0, nullable=False)
    soil_texture: Mapped[str] = mapped_column(String(48), default="loamy", nullable=False)
    fertility_class: Mapped[Optional[str]] = mapped_column(String(32), nullable=True)
    suitability_score: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    data_source: Mapped[str] = mapped_column(String(48), default="lab_upload", nullable=False)
    quality_score: Mapped[float] = mapped_column(Float, default=1.0, nullable=False)
    sampled_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)

    field: Mapped["Field"] = relationship(back_populates="soil_samples")
