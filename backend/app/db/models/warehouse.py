"""Historical Data Warehouse (Star Schema), Data Lake Catalog, Feature Store & Pipeline Run ORM Models."""

from __future__ import annotations

from datetime import datetime
from typing import Optional

from sqlalchemy import JSON, Boolean, DateTime, Float, ForeignKey, Index, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column

from backend.app.db.base import Base, TenantMixin, TimestampMixin, new_uuid, utcnow


class DimFarm(Base, TimestampMixin, TenantMixin):
    __tablename__ = "dw_dim_farms"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_uuid)
    source_farm_id: Mapped[str] = mapped_column(String(36), nullable=False, index=True)
    name: Mapped[str] = mapped_column(String(150), nullable=False)
    region: Mapped[str] = mapped_column(String(100), nullable=False, index=True)
    climate_zone: Mapped[str] = mapped_column(String(80), nullable=False)
    total_area_hectares: Mapped[float] = mapped_column(Float, nullable=False)


class DimField(Base, TimestampMixin, TenantMixin):
    __tablename__ = "dw_dim_fields"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_uuid)
    source_field_id: Mapped[str] = mapped_column(String(36), nullable=False, index=True)
    farm_id: Mapped[str] = mapped_column(String(36), nullable=False, index=True)
    name: Mapped[str] = mapped_column(String(120), nullable=False)
    soil_type: Mapped[str] = mapped_column(String(64), nullable=False)
    area_hectares: Mapped[float] = mapped_column(Float, nullable=False)


class DimCrop(Base, TimestampMixin):
    __tablename__ = "dw_dim_crops"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_uuid)
    crop_name: Mapped[str] = mapped_column(String(80), unique=True, nullable=False, index=True)
    category: Mapped[str] = mapped_column(String(64), default="cereal", nullable=False)


class FactAgriObservation(Base, TimestampMixin, TenantMixin):
    __tablename__ = "dw_fact_agri_observations"
    __table_args__ = (
        Index("ix_dw_fact_tenant_date_region", "tenant_id", "date_key", "region"),
    )

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_uuid)
    date_key: Mapped[int] = mapped_column(Integer, nullable=False, index=True)  # YYYYMMDD partition key
    farm_id: Mapped[str] = mapped_column(String(36), nullable=False, index=True)
    field_id: Mapped[str] = mapped_column(String(36), nullable=False, index=True)
    region: Mapped[str] = mapped_column(String(100), nullable=False)
    crop_name: Mapped[str] = mapped_column(String(80), default="unassigned", nullable=False)
    area_hectares: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    soil_suitability_score: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    ndvi_mean: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    predicted_yield_t_ha: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    rainfall_mm: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    net_margin_usd: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)


class FeatureStoreRecord(Base, TimestampMixin, TenantMixin):
    __tablename__ = "feature_store_records"
    __table_args__ = (
        Index("ix_fs_tenant_entity_group", "tenant_id", "entity_id", "feature_group"),
    )

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_uuid)
    entity_id: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    entity_type: Mapped[str] = mapped_column(String(48), default="field", nullable=False)
    feature_group: Mapped[str] = mapped_column(String(80), nullable=False)
    version: Mapped[int] = mapped_column(Integer, default=1, nullable=False)
    features: Mapped[dict] = mapped_column(JSON, default=dict, nullable=False)
    computed_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)


class DataLakePartition(Base, TimestampMixin, TenantMixin):
    __tablename__ = "data_lake_partitions"
    __table_args__ = (
        Index("ix_lake_tenant_zone_domain", "tenant_id", "zone", "domain"),
    )

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_uuid)
    zone: Mapped[str] = mapped_column(String(24), nullable=False)  # bronze | silver | gold
    domain: Mapped[str] = mapped_column(String(64), nullable=False)
    partition_key: Mapped[str] = mapped_column(String(64), nullable=False)  # year=YYYY/month=MM/day=DD
    version: Mapped[str] = mapped_column(String(24), default="v1", nullable=False)
    storage_uri: Mapped[str] = mapped_column(String(500), nullable=False)
    checksum_sha256: Mapped[str] = mapped_column(String(64), nullable=False)
    row_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    size_bytes: Mapped[int] = mapped_column(Integer, default=0, nullable=False)


class DataQualityReport(Base, TimestampMixin, TenantMixin):
    __tablename__ = "data_quality_reports"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_uuid)
    dataset_name: Mapped[str] = mapped_column(String(120), nullable=False, index=True)
    domain: Mapped[str] = mapped_column(String(64), nullable=False)
    row_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    rules_passed: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    rules_failed: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    quality_score: Mapped[float] = mapped_column(Float, default=1.0, nullable=False)
    passed: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    rule_results: Mapped[list] = mapped_column(JSON, default=list, nullable=False)


class PipelineRun(Base, TimestampMixin, TenantMixin):
    __tablename__ = "pipeline_runs"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_uuid)
    dag_id: Mapped[str] = mapped_column(String(120), nullable=False, index=True)
    status: Mapped[str] = mapped_column(String(32), default="running", nullable=False)
    trigger_type: Mapped[str] = mapped_column(String(32), default="manual", nullable=False)
    execution_order: Mapped[list] = mapped_column(JSON, default=list, nullable=False)
    summary: Mapped[dict] = mapped_column(JSON, default=dict, nullable=False)
    started_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)
    completed_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)


class PipelineTaskRun(Base, TimestampMixin, TenantMixin):
    __tablename__ = "pipeline_task_runs"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_uuid)
    pipeline_run_id: Mapped[str] = mapped_column(
        ForeignKey("pipeline_runs.id", ondelete="CASCADE"), nullable=False, index=True
    )
    task_id: Mapped[str] = mapped_column(String(120), nullable=False)
    status: Mapped[str] = mapped_column(String(32), nullable=False)
    attempts: Mapped[int] = mapped_column(Integer, default=1, nullable=False)
    duration_ms: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    error_message: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
