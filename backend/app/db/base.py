"""SQLAlchemy declarative base and shared multi-tenant / timestamp mixins."""

from __future__ import annotations

from datetime import datetime, timezone
from uuid import uuid4

from sqlalchemy import DateTime, String
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column


def utcnow() -> datetime:
    """Return timezone-aware UTC timestamp."""
    return datetime.now(timezone.utc)


def new_uuid() -> str:
    """Generate UUID4 string primary key."""
    return str(uuid4())


class Base(DeclarativeBase):
    """Root declarative base for all AgriCloud ORM models."""


class TimestampMixin:
    """Audit timestamps on entities."""

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=utcnow,
        nullable=False,
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=utcnow,
        onupdate=utcnow,
        nullable=False,
    )


class TenantMixin:
    """Multi-tenant isolation column present on all tenant-scoped tables."""

    tenant_id: Mapped[str] = mapped_column(String(36), index=True, nullable=False)
