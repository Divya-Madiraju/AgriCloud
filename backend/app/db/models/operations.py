"""Operational Agronomy ORM Models: Weather, Disease, Pest, Irrigation, Fertilizer."""

from __future__ import annotations

from datetime import datetime
from typing import Optional

from sqlalchemy import JSON, Boolean, DateTime, Float, ForeignKey, Index, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column

from backend.app.db.base import Base, TenantMixin, TimestampMixin, new_uuid, utcnow


class WeatherObservation(Base, TimestampMixin, TenantMixin):
    __tablename__ = "weather_observations"
    __table_args__ = (
        Index("ix_wx_tenant_region_obs", "tenant_id", "region", "observed_at"),
    )

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_uuid)
    farm_id: Mapped[Optional[str]] = mapped_column(
        ForeignKey("farms.id", ondelete="CASCADE"), nullable=True, index=True
    )
    region: Mapped[str] = mapped_column(String(100), nullable=False, index=True)
    temperature_c: Mapped[float] = mapped_column(Float, nullable=False)
    humidity_pct: Mapped[float] = mapped_column(Float, nullable=False)
    rainfall_mm: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    wind_speed_kmh: Mapped[float] = mapped_column(Float, default=8.0, nullable=False)
    solar_radiation_mj: Mapped[float] = mapped_column(Float, default=18.5, nullable=False)
    risk_level: Mapped[str] = mapped_column(String(32), default="low", nullable=False)
    risk_type: Mapped[str] = mapped_column(String(48), default="none", nullable=False)
    provider: Mapped[str] = mapped_column(String(64), default="open-meteo", nullable=False)
    observed_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)


class DiseaseDetection(Base, TimestampMixin, TenantMixin):
    __tablename__ = "disease_detections"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_uuid)
    field_id: Mapped[str] = mapped_column(
        ForeignKey("fields.id", ondelete="CASCADE"), nullable=False, index=True
    )
    crop_name: Mapped[str] = mapped_column(String(80), nullable=False)
    image_filename: Mapped[str] = mapped_column(String(255), nullable=False)
    predicted_disease: Mapped[str] = mapped_column(String(120), nullable=False)
    confidence: Mapped[float] = mapped_column(Float, nullable=False)
    severity: Mapped[str] = mapped_column(String(32), nullable=False)
    treatment_plan: Mapped[str] = mapped_column(Text, nullable=False)
    visual_features: Mapped[dict] = mapped_column(JSON, default=dict, nullable=False)
    model_version: Mapped[str] = mapped_column(String(48), default="cv-leafnet-v1", nullable=False)


class PestObservation(Base, TimestampMixin, TenantMixin):
    __tablename__ = "pest_observations"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_uuid)
    field_id: Mapped[str] = mapped_column(
        ForeignKey("fields.id", ondelete="CASCADE"), nullable=False, index=True
    )
    crop_name: Mapped[str] = mapped_column(String(80), nullable=False)
    pest_species: Mapped[str] = mapped_column(String(120), nullable=False)
    trap_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    infestation_level: Mapped[str] = mapped_column(String(32), nullable=False)
    confidence: Mapped[float] = mapped_column(Float, default=0.85, nullable=False)
    ipm_recommendation: Mapped[str] = mapped_column(Text, nullable=False)
    observed_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)


class IrrigationSchedule(Base, TimestampMixin, TenantMixin):
    __tablename__ = "irrigation_schedules"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_uuid)
    field_id: Mapped[str] = mapped_column(
        ForeignKey("fields.id", ondelete="CASCADE"), nullable=False, index=True
    )
    crop_name: Mapped[str] = mapped_column(String(80), nullable=False)
    et0_mm_day: Mapped[float] = mapped_column(Float, nullable=False)
    recommended_water_mm: Mapped[float] = mapped_column(Float, nullable=False)
    duration_minutes: Mapped[int] = mapped_column(Integer, nullable=False)
    method: Mapped[str] = mapped_column(String(48), default="drip", nullable=False)
    scheduled_for: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    executed: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    rationale: Mapped[str] = mapped_column(Text, default="", nullable=False)


class FertilizerRecord(Base, TimestampMixin, TenantMixin):
    __tablename__ = "fertilizer_records"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_uuid)
    field_id: Mapped[str] = mapped_column(
        ForeignKey("fields.id", ondelete="CASCADE"), nullable=False, index=True
    )
    crop_name: Mapped[str] = mapped_column(String(80), nullable=False)
    nitrogen_kg_ha: Mapped[float] = mapped_column(Float, nullable=False)
    phosphorus_kg_ha: Mapped[float] = mapped_column(Float, nullable=False)
    potassium_kg_ha: Mapped[float] = mapped_column(Float, nullable=False)
    product_blend: Mapped[str] = mapped_column(String(120), nullable=False)
    application_stage: Mapped[str] = mapped_column(String(64), default="basal", nullable=False)
    applied_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    rationale: Mapped[str] = mapped_column(Text, default="", nullable=False)
