"""Supply Chain, Equipment, Finance, Insurance, and Subsidies ORM Models."""

from __future__ import annotations

from datetime import date, datetime
from typing import Optional

from sqlalchemy import JSON, Boolean, Date, DateTime, Float, ForeignKey, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column

from backend.app.db.base import Base, TenantMixin, TimestampMixin, new_uuid, utcnow


class Supplier(Base, TimestampMixin, TenantMixin):
    __tablename__ = "suppliers"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_uuid)
    name: Mapped[str] = mapped_column(String(150), nullable=False)
    category: Mapped[str] = mapped_column(String(64), nullable=False)
    region: Mapped[str] = mapped_column(String(80), nullable=False)
    contact_email: Mapped[str] = mapped_column(String(150), nullable=False)
    rating: Mapped[float] = mapped_column(Float, default=4.5, nullable=False)
    verified: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)


class InventoryItem(Base, TimestampMixin, TenantMixin):
    __tablename__ = "inventory_items"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_uuid)
    supplier_id: Mapped[Optional[str]] = mapped_column(
        ForeignKey("suppliers.id", ondelete="SET NULL"), nullable=True
    )
    sku: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    name: Mapped[str] = mapped_column(String(150), nullable=False)
    category: Mapped[str] = mapped_column(String(64), nullable=False)
    quantity: Mapped[float] = mapped_column(Float, nullable=False)
    unit: Mapped[str] = mapped_column(String(24), default="kg", nullable=False)
    unit_price: Mapped[float] = mapped_column(Float, nullable=False)
    reorder_threshold: Mapped[float] = mapped_column(Float, default=20.0, nullable=False)


class SupplyOrder(Base, TimestampMixin, TenantMixin):
    __tablename__ = "supply_orders"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_uuid)
    supplier_id: Mapped[Optional[str]] = mapped_column(
        ForeignKey("suppliers.id", ondelete="SET NULL"), nullable=True
    )
    item_name: Mapped[str] = mapped_column(String(150), nullable=False)
    quantity: Mapped[float] = mapped_column(Float, nullable=False)
    total_amount: Mapped[float] = mapped_column(Float, nullable=False)
    status: Mapped[str] = mapped_column(String(32), default="pending", nullable=False)
    expected_delivery: Mapped[Optional[date]] = mapped_column(Date, nullable=True)


class EquipmentAsset(Base, TimestampMixin, TenantMixin):
    __tablename__ = "equipment_assets"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_uuid)
    farm_id: Mapped[Optional[str]] = mapped_column(
        ForeignKey("farms.id", ondelete="SET NULL"), nullable=True
    )
    name: Mapped[str] = mapped_column(String(120), nullable=False)
    equipment_type: Mapped[str] = mapped_column(String(64), nullable=False)
    hours_operated: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    status: Mapped[str] = mapped_column(String(32), default="operational", nullable=False)
    next_maintenance_date: Mapped[Optional[date]] = mapped_column(Date, nullable=True)


class FinancialTransaction(Base, TimestampMixin, TenantMixin):
    __tablename__ = "financial_transactions"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_uuid)
    farm_id: Mapped[Optional[str]] = mapped_column(
        ForeignKey("farms.id", ondelete="SET NULL"), nullable=True, index=True
    )
    tx_type: Mapped[str] = mapped_column(String(24), nullable=False)  # income | expense
    category: Mapped[str] = mapped_column(String(64), nullable=False)
    amount: Mapped[float] = mapped_column(Float, nullable=False)
    currency: Mapped[str] = mapped_column(String(8), default="USD", nullable=False)
    description: Mapped[str] = mapped_column(String(255), default="", nullable=False)
    occurred_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)


class InsurancePolicy(Base, TimestampMixin, TenantMixin):
    __tablename__ = "insurance_policies"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_uuid)
    farm_id: Mapped[str] = mapped_column(
        ForeignKey("farms.id", ondelete="CASCADE"), nullable=False, index=True
    )
    provider: Mapped[str] = mapped_column(String(120), nullable=False)
    coverage_type: Mapped[str] = mapped_column(String(80), nullable=False)
    coverage_amount: Mapped[float] = mapped_column(Float, nullable=False)
    premium_amount: Mapped[float] = mapped_column(Float, nullable=False)
    risk_score: Mapped[float] = mapped_column(Float, default=0.25, nullable=False)
    status: Mapped[str] = mapped_column(String(32), default="active", nullable=False)


class SubsidyScheme(Base, TimestampMixin):
    __tablename__ = "subsidy_schemes"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_uuid)
    code: Mapped[str] = mapped_column(String(64), unique=True, nullable=False)
    title: Mapped[str] = mapped_column(String(200), nullable=False)
    region: Mapped[str] = mapped_column(String(80), nullable=False)
    max_grant_amount: Mapped[float] = mapped_column(Float, nullable=False)
    eligibility_rules: Mapped[dict] = mapped_column(JSON, default=dict, nullable=False)
    description: Mapped[str] = mapped_column(Text, nullable=False)


class SubsidyApplication(Base, TimestampMixin, TenantMixin):
    __tablename__ = "subsidy_applications"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_uuid)
    scheme_id: Mapped[str] = mapped_column(
        ForeignKey("subsidy_schemes.id", ondelete="CASCADE"), nullable=False
    )
    farm_id: Mapped[str] = mapped_column(
        ForeignKey("farms.id", ondelete="CASCADE"), nullable=False
    )
    eligibility_score: Mapped[float] = mapped_column(Float, nullable=False)
    status: Mapped[str] = mapped_column(String(32), default="submitted", nullable=False)
