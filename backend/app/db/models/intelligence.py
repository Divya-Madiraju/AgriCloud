"""Satellite, Yield, Harvest, Market Intelligence, and MLOps ORM Models."""

from __future__ import annotations

from datetime import date, datetime
from typing import Optional

from sqlalchemy import JSON, Boolean, Date, DateTime, Float, ForeignKey, Index, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column

from backend.app.db.base import Base, TenantMixin, TimestampMixin, new_uuid, utcnow


class SatelliteObservation(Base, TimestampMixin, TenantMixin):
    __tablename__ = "satellite_observations"
    __table_args__ = (
        Index("ix_sat_tenant_field_cap", "tenant_id", "field_id", "captured_at"),
    )

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_uuid)
    field_id: Mapped[str] = mapped_column(
        ForeignKey("fields.id", ondelete="CASCADE"), nullable=False, index=True
    )
    provider: Mapped[str] = mapped_column(String(64), default="sentinel-2", nullable=False)
    ndvi: Mapped[float] = mapped_column(Float, nullable=False)
    evi: Mapped[float] = mapped_column(Float, nullable=False)
    ndwi: Mapped[float] = mapped_column(Float, default=0.15, nullable=False)
    cloud_cover_pct: Mapped[float] = mapped_column(Float, default=5.0, nullable=False)
    land_cover_class: Mapped[str] = mapped_column(String(64), default="healthy_cropland", nullable=False)
    stress_index: Mapped[float] = mapped_column(Float, default=0.1, nullable=False)
    captured_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)


class YieldPrediction(Base, TimestampMixin, TenantMixin):
    __tablename__ = "yield_predictions"
    __table_args__ = (
        Index("ix_yield_tenant_field_created", "tenant_id", "field_id", "created_at"),
    )

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_uuid)
    field_id: Mapped[str] = mapped_column(
        ForeignKey("fields.id", ondelete="CASCADE"), nullable=False, index=True
    )
    crop_name: Mapped[str] = mapped_column(String(80), nullable=False)
    predicted_yield_t_ha: Mapped[float] = mapped_column(Float, nullable=False)
    confidence_low_t_ha: Mapped[float] = mapped_column(Float, nullable=False)
    confidence_high_t_ha: Mapped[float] = mapped_column(Float, nullable=False)
    estimated_harvest_days: Mapped[int] = mapped_column(Integer, default=45, nullable=False)
    feature_attributions: Mapped[dict] = mapped_column(JSON, default=dict, nullable=False)
    model_version: Mapped[str] = mapped_column(String(64), default="yield-gbm-v1", nullable=False)


class HarvestRecord(Base, TimestampMixin, TenantMixin):
    __tablename__ = "harvest_records"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_uuid)
    field_id: Mapped[str] = mapped_column(
        ForeignKey("fields.id", ondelete="CASCADE"), nullable=False, index=True
    )
    crop_name: Mapped[str] = mapped_column(String(80), nullable=False)
    planned_date: Mapped[date] = mapped_column(Date, nullable=False)
    actual_date: Mapped[Optional[date]] = mapped_column(Date, nullable=True)
    actual_yield_tonnes: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    quality_grade: Mapped[str] = mapped_column(String(32), default="Grade A", nullable=False)
    crew_assigned: Mapped[str] = mapped_column(String(120), default="Harvest Team 1", nullable=False)
    status: Mapped[str] = mapped_column(String(32), default="scheduled", nullable=False)


class MarketPrice(Base, TimestampMixin, TenantMixin):
    __tablename__ = "market_prices"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_uuid)
    commodity: Mapped[str] = mapped_column(String(80), nullable=False, index=True)
    market_hub: Mapped[str] = mapped_column(String(120), nullable=False)
    region: Mapped[str] = mapped_column(String(80), nullable=False)
    price_per_tonne: Mapped[float] = mapped_column(Float, nullable=False)
    currency: Mapped[str] = mapped_column(String(8), default="USD", nullable=False)
    demand_index: Mapped[float] = mapped_column(Float, default=1.0, nullable=False)
    recorded_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)


class AIModelRecord(Base, TimestampMixin):
    __tablename__ = "ai_models"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_uuid)
    name: Mapped[str] = mapped_column(String(120), unique=True, nullable=False, index=True)
    task_type: Mapped[str] = mapped_column(String(64), nullable=False)
    algorithm: Mapped[str] = mapped_column(String(80), nullable=False)
    dataset_source: Mapped[str] = mapped_column(String(120), nullable=False)
    description: Mapped[str] = mapped_column(Text, default="", nullable=False)
    active_version: Mapped[str] = mapped_column(String(48), default="v1.0.0", nullable=False)


class ModelVersion(Base, TimestampMixin):
    __tablename__ = "model_versions"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_uuid)
    model_name: Mapped[str] = mapped_column(
        ForeignKey("ai_models.name", ondelete="CASCADE"), nullable=False, index=True
    )
    version: Mapped[str] = mapped_column(String(48), nullable=False)
    metrics: Mapped[dict] = mapped_column(JSON, default=dict, nullable=False)
    artifact_path: Mapped[str] = mapped_column(String(255), nullable=False)
    dataset_provenance: Mapped[str] = mapped_column(String(120), nullable=False)
    is_production: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)


class DriftReport(Base, TimestampMixin, TenantMixin):
    __tablename__ = "drift_reports"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_uuid)
    model_name: Mapped[str] = mapped_column(String(120), nullable=False, index=True)
    psi_score: Mapped[float] = mapped_column(Float, nullable=False)
    ks_p_value: Mapped[float] = mapped_column(Float, nullable=False)
    drift_detected: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    retrain_triggered: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    details: Mapped[dict] = mapped_column(JSON, default=dict, nullable=False)


class MLExperimentRun(Base, TimestampMixin, TenantMixin):
    __tablename__ = "ml_experiment_runs"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_uuid)
    experiment_name: Mapped[str] = mapped_column(String(120), nullable=False, index=True)
    model_name: Mapped[str] = mapped_column(String(120), nullable=False, index=True)
    algorithm: Mapped[str] = mapped_column(String(80), nullable=False)
    version: Mapped[str] = mapped_column(String(48), nullable=False)
    random_seed: Mapped[int] = mapped_column(Integer, default=42, nullable=False)
    hyperparameters: Mapped[dict] = mapped_column(JSON, default=dict, nullable=False)
    metrics: Mapped[dict] = mapped_column(JSON, default=dict, nullable=False)
    dataset_provenance: Mapped[str] = mapped_column(String(120), default="synthetic_agronomic_simulation", nullable=False)
    artifact_path: Mapped[str] = mapped_column(String(255), default="", nullable=False)
    artifact_sha256: Mapped[str] = mapped_column(String(64), default="", nullable=False)
    status: Mapped[str] = mapped_column(String(32), default="completed", nullable=False)
    duration_ms: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
