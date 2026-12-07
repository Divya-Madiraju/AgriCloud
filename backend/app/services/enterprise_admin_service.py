"""Enterprise Organization Management, Subscription Quotas, Permissions Matrix & Admin Reporting."""

from __future__ import annotations

from typing import Any, Dict, List

from sqlalchemy.orm import Session

from backend.app.db.models.agriculture import Farm, Field
from backend.app.db.models.iam import AuditLog, Role, Tenant, TenantSubscription, User
from backend.app.db.models.platform import AnalyticsReport, IoTDevice, WebhookEndpoint

PLAN_QUOTAS = {
    "starter": {"max_users": 10, "max_farms": 15, "max_iot_devices": 50, "monthly_api_quota": 50000},
    "professional": {"max_users": 40, "max_farms": 80, "max_iot_devices": 300, "monthly_api_quota": 200000},
    "enterprise": {"max_users": 250, "max_farms": 500, "max_iot_devices": 2500, "monthly_api_quota": 1000000},
}


def get_or_create_subscription(db: Session, tenant: Tenant) -> TenantSubscription:
    """Return active subscription for tenant, initializing defaults if absent."""
    sub = db.query(TenantSubscription).filter(TenantSubscription.tenant_id == tenant.id).first()
    if not sub:
        limits = PLAN_QUOTAS.get(tenant.plan_tier, PLAN_QUOTAS["enterprise"])
        sub = TenantSubscription(
            tenant_id=tenant.id,
            plan_tier=tenant.plan_tier,
            **limits,
        )
        db.add(sub)
        db.commit()
        db.refresh(sub)
    return sub


def compute_tenant_usage_summary(db: Session, tenant: Tenant) -> Dict[str, Any]:
    """Measure live tenant resource usage against subscription quotas."""
    sub = get_or_init = get_or_create_subscription(db, tenant)
    users_used = db.query(User).filter(User.tenant_id == tenant.id).count()
    farms_used = db.query(Farm).filter(Farm.tenant_id == tenant.id).count()
    fields_used = db.query(Field).filter(Field.tenant_id == tenant.id).count()
    iot_used = db.query(IoTDevice).filter(IoTDevice.tenant_id == tenant.id).count()
    webhooks_used = db.query(WebhookEndpoint).filter(WebhookEndpoint.tenant_id == tenant.id).count()
    audit_events = db.query(AuditLog).filter(AuditLog.tenant_id == tenant.id).count()

    return {
        "tenant_id": tenant.id,
        "organization_name": tenant.name,
        "plan_tier": sub.plan_tier,
        "status": sub.status,
        "quotas": {
            "users": {"used": users_used, "limit": sub.max_users, "pct": round(users_used / max(1, sub.max_users) * 100, 1)},
            "farms": {"used": farms_used, "limit": sub.max_farms, "pct": round(farms_used / max(1, sub.max_farms) * 100, 1)},
            "iot_devices": {"used": iot_used, "limit": sub.max_iot_devices, "pct": round(iot_used / max(1, sub.max_iot_devices) * 100, 1)},
            "api_calls": {"used": sub.api_calls_used, "limit": sub.monthly_api_quota, "pct": round(sub.api_calls_used / max(1, sub.monthly_api_quota) * 100, 1)},
        },
        "additional_metrics": {
            "fields": fields_used,
            "webhooks": webhooks_used,
            "audit_events": audit_events,
        },
    }


def get_permissions_matrix(db: Session) -> List[Dict[str, Any]]:
    """Return system RBAC roles and their mapped permission codes."""
    roles = db.query(Role).order_by(Role.name.asc()).all()
    matrix: List[Dict[str, Any]] = []
    for role in roles:
        perms = sorted(rp.permission.code for rp in role.permissions if rp.permission)
        matrix.append(
            {
                "role": role.name,
                "description": role.description,
                "permissions": perms,
            }
        )
    return matrix


def build_admin_executive_report(db: Session, tenant: Tenant) -> Dict[str, Any]:
    """Build tenant-specific administrative, security, and operational report."""
    usage = compute_tenant_usage_summary(db, tenant)
    recent_audits = (
        db.query(AuditLog)
        .filter(AuditLog.tenant_id == tenant.id)
        .order_by(AuditLog.created_at.desc())
        .limit(10)
        .all()
    )
    reports_count = db.query(AnalyticsReport).filter(AnalyticsReport.tenant_id == tenant.id).count()
    return {
        "organization": {
            "id": tenant.id,
            "name": tenant.name,
            "slug": tenant.slug,
            "region": tenant.region,
            "plan_tier": tenant.plan_tier,
            "is_active": tenant.is_active,
        },
        "usage": usage,
        "generated_reports_count": reports_count,
        "recent_audit_actions": [
            {"action": a.action, "resource_type": a.resource_type, "created_at": a.created_at.isoformat()}
            for a in recent_audits
        ],
    }
