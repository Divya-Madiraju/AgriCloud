"""Modules 20, 21, 22, 24: Notifications, Analytics & Reports, Research Workspace, Admin Console."""

from __future__ import annotations

from typing import Any, Dict, List, Optional

from fastapi import APIRouter, Depends, HTTPException, Query, status
from fastapi.responses import PlainTextResponse
from pydantic import BaseModel, Field as PydanticField
from sqlalchemy.orm import Session

from backend.app.api.deps import get_current_user, require_roles
from backend.app.db.models.agriculture import Farm, Field, SoilSample
from backend.app.db.models.iam import Tenant, User
from backend.app.db.models.intelligence import YieldPrediction
from backend.app.db.models.platform import AnalyticsReport, IoTDevice, Notification, ResearchExperiment
from backend.app.db.session import get_db
from backend.app.schemas.domain import ExperimentCreate
from backend.app.services.audit_service import record_audit
from backend.app.services.enterprise_admin_service import (
    PLAN_QUOTAS,
    build_admin_executive_report,
    compute_tenant_usage_summary,
    get_or_create_subscription,
    get_permissions_matrix,
)
from backend.app.services.report_service import format_report_csv, format_report_markdown

router = APIRouter(tags=["20, 21, 22, 24. Notifications, Reports, Research & Admin"])


@router.get("/notifications")
def list_notifications(current_user: User = Depends(get_current_user), db: Session = Depends(get_db)) -> list:
    rows = (
        db.query(Notification)
        .filter(Notification.tenant_id == current_user.tenant_id)
        .order_by(Notification.created_at.desc())
        .limit(30)
        .all()
    )
    return [
        {
            "id": n.id,
            "title": n.title,
            "message": n.message,
            "severity": n.severity,
            "is_read": n.is_read,
            "created_at": n.created_at,
        }
        for n in rows
    ]


@router.post("/reports/generate")
def generate_farm_report(current_user: User = Depends(get_current_user), db: Session = Depends(get_db)) -> dict:
    """Compile tenant-level agronomic, soil, yield, and IoT summary report."""
    farms_count = db.query(Farm).filter(Farm.tenant_id == current_user.tenant_id).count()
    fields_count = db.query(Field).filter(Field.tenant_id == current_user.tenant_id).count()
    soil_count = db.query(SoilSample).filter(SoilSample.tenant_id == current_user.tenant_id).count()
    yield_count = db.query(YieldPrediction).filter(YieldPrediction.tenant_id == current_user.tenant_id).count()
    iot_count = db.query(IoTDevice).filter(IoTDevice.tenant_id == current_user.tenant_id).count()

    payload = {
        "farms": farms_count,
        "fields": fields_count,
        "soil_samples": soil_count,
        "yield_predictions": yield_count,
        "iot_devices": iot_count,
    }
    report = AnalyticsReport(
        tenant_id=current_user.tenant_id,
        title="Executive Farm Intelligence Summary",
        report_type="tenant_summary",
        format="json",
        payload=payload,
    )
    db.add(report)
    db.commit()
    db.refresh(report)
    return {"id": report.id, "title": report.title, "payload": payload, "created_at": report.created_at}


@router.get("/reports/{report_id}/export", response_class=PlainTextResponse)
def export_farm_report(
    report_id: str,
    fmt: str = Query(default="markdown", pattern="^(markdown|csv)$"),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> PlainTextResponse:
    """Export generated analytics report as Markdown or CSV."""
    report = db.query(AnalyticsReport).filter(
        AnalyticsReport.id == report_id,
        AnalyticsReport.tenant_id == current_user.tenant_id,
    ).first()
    if not report:
        raise HTTPException(status_code=404, detail="Report not found in tenant")
    if fmt == "csv":
        return PlainTextResponse(format_report_csv(report.payload), media_type="text/csv")
    return PlainTextResponse(format_report_markdown(report.title, report.id, report.payload), media_type="text/markdown")


@router.post("/research/experiments", status_code=status.HTTP_201_CREATED)
def create_experiment(
    payload: ExperimentCreate,
    current_user: User = Depends(require_roles("researcher", "agronomist", "admin")),
    db: Session = Depends(get_db),
) -> dict:
    exp = ResearchExperiment(tenant_id=current_user.tenant_id, **payload.model_dump())
    db.add(exp)
    db.commit()
    db.refresh(exp)
    return {"id": exp.id, "title": exp.title, "hypothesis": exp.hypothesis, "crop_name": exp.crop_name, "status": exp.status}


@router.get("/research/experiments")
def list_experiments(current_user: User = Depends(get_current_user), db: Session = Depends(get_db)) -> list:
    rows = db.query(ResearchExperiment).filter(ResearchExperiment.tenant_id == current_user.tenant_id).all()
    return [{"id": r.id, "title": r.title, "hypothesis": r.hypothesis, "crop_name": r.crop_name, "status": r.status, "parameters": r.parameters} for r in rows]


@router.get("/admin/overview")
def admin_console_overview(
    current_user: User = Depends(require_roles("admin")),
    db: Session = Depends(get_db),
) -> dict:
    """Admin-only tenant diagnostics and user directory."""
    users = db.query(User).filter(User.tenant_id == current_user.tenant_id).all()
    return {
        "tenant_id": current_user.tenant_id,
        "user_count": len(users),
        "users": [
            {"id": u.id, "email": u.email, "full_name": u.full_name, "role_name": u.role_name, "is_active": u.is_active}
            for u in users
        ],
    }


class OrganizationUpdateRequest(BaseModel):
    name: Optional[str] = PydanticField(default=None, min_length=2, max_length=150)
    region: Optional[str] = PydanticField(default=None, min_length=2, max_length=80)
    plan_tier: Optional[str] = PydanticField(default=None, pattern="^(starter|professional|enterprise)$")


@router.patch("/notifications/{notification_id}/read")
def mark_notification_read(
    notification_id: str,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> Dict[str, Any]:
    notif = db.query(Notification).filter(
        Notification.id == notification_id,
        Notification.tenant_id == current_user.tenant_id,
    ).first()
    if not notif:
        raise HTTPException(status_code=404, detail="Notification not found in tenant")
    notif.is_read = True
    db.commit()
    return {"id": notif.id, "is_read": notif.is_read}


@router.post("/notifications/mark-all-read")
def mark_all_notifications_read(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> Dict[str, int]:
    updated = (
        db.query(Notification)
        .filter(Notification.tenant_id == current_user.tenant_id, Notification.is_read.is_(False))
        .update({"is_read": True})
    )
    db.commit()
    return {"marked_read": int(updated)}


@router.get("/admin/organization")
def get_organization_profile(
    current_user: User = Depends(require_roles("admin")),
    db: Session = Depends(get_db),
) -> Dict[str, Any]:
    tenant = db.query(Tenant).filter(Tenant.id == current_user.tenant_id).first()
    if not tenant:
        raise HTTPException(status_code=404, detail="Organization not found")
    return {
        "id": tenant.id,
        "name": tenant.name,
        "slug": tenant.slug,
        "region": tenant.region,
        "plan_tier": tenant.plan_tier,
        "is_active": tenant.is_active,
    }


@router.patch("/admin/organization")
def update_organization_profile(
    payload: OrganizationUpdateRequest,
    current_user: User = Depends(require_roles("admin")),
    db: Session = Depends(get_db),
) -> Dict[str, Any]:
    tenant = db.query(Tenant).filter(Tenant.id == current_user.tenant_id).first()
    if not tenant:
        raise HTTPException(status_code=404, detail="Organization not found")
    if payload.name is not None:
        tenant.name = payload.name
    if payload.region is not None:
        tenant.region = payload.region
    if payload.plan_tier is not None:
        tenant.plan_tier = payload.plan_tier
        sub = get_or_create_subscription(db, tenant)
        limits = PLAN_QUOTAS[payload.plan_tier]
        sub.plan_tier = payload.plan_tier
        sub.max_users = limits["max_users"]
        sub.max_farms = limits["max_farms"]
        sub.max_iot_devices = limits["max_iot_devices"]
        sub.monthly_api_quota = limits["monthly_api_quota"]

    record_audit(
        db,
        tenant_id=tenant.id,
        actor_user_id=current_user.id,
        action="organization.updated",
        resource_type="tenant",
        resource_id=tenant.id,
        details=payload.model_dump(exclude_none=True),
    )
    db.commit()
    db.refresh(tenant)
    return {
        "id": tenant.id,
        "name": tenant.name,
        "region": tenant.region,
        "plan_tier": tenant.plan_tier,
        "is_active": tenant.is_active,
    }


@router.get("/admin/subscription-usage")
def get_subscription_usage(
    current_user: User = Depends(require_roles("admin", "business", "analyst")),
    db: Session = Depends(get_db),
) -> Dict[str, Any]:
    tenant = db.query(Tenant).filter(Tenant.id == current_user.tenant_id).first()
    if not tenant:
        raise HTTPException(status_code=404, detail="Organization not found")
    return compute_tenant_usage_summary(db=db, tenant=tenant)


@router.get("/admin/permissions-matrix")
def list_permissions_matrix(
    _current_user: User = Depends(require_roles("admin")),
    db: Session = Depends(get_db),
) -> List[Dict[str, Any]]:
    return get_permissions_matrix(db=db)


@router.get("/admin/executive-report")
def get_admin_executive_report(
    current_user: User = Depends(require_roles("admin")),
    db: Session = Depends(get_db),
) -> Dict[str, Any]:
    tenant = db.query(Tenant).filter(Tenant.id == current_user.tenant_id).first()
    if not tenant:
        raise HTTPException(status_code=404, detail="Organization not found")
    return build_admin_executive_report(db=db, tenant=tenant)
