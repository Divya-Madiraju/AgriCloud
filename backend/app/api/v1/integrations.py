"""Module 26: API & Integration Hub (Signed Webhooks + External Weather/Market Connectors)."""

from __future__ import annotations

import secrets
from typing import Any, Dict, List

from fastapi import APIRouter, Body, Depends, HTTPException, status
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from backend.app.api.deps import get_current_user
from backend.app.core.security import hash_token
from backend.app.db.models.iam import User
from backend.app.db.models.intelligence import MarketPrice
from backend.app.db.models.operations import WeatherObservation
from backend.app.db.models.platform import WebhookDelivery, WebhookEndpoint
from backend.app.db.session import get_db
from backend.app.services.webhook_service import dispatch_tenant_webhook_event
from data_engineering.connectors.market_connector import ingest_market_feed_records
from data_engineering.connectors.weather_connector import normalize_open_meteo_payload
from ml.pipelines.yield_weather import get_weather_risk_model

router = APIRouter(prefix="/integrations", tags=["26. Integration Hub & Webhooks"])


class WebhookCreateRequest(BaseModel):
    name: str = Field(min_length=2, max_length=120)
    target_url: str = Field(min_length=8, max_length=500)
    event_types: List[str] = Field(default_factory=lambda: ["*"])


@router.post("/webhooks", status_code=status.HTTP_201_CREATED)
def register_webhook(
    payload: WebhookCreateRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> Dict[str, Any]:
    """Register an outbound webhook endpoint with generated HMAC signing secret."""
    if not payload.target_url.startswith(("https://", "http://")):
        raise HTTPException(status_code=422, detail="target_url must use http or https scheme")
    raw_secret = f"whsec_{secrets.token_urlsafe(24)}"
    ep = WebhookEndpoint(
        tenant_id=current_user.tenant_id,
        name=payload.name,
        target_url=payload.target_url,
        event_types=payload.event_types,
        secret_hash=hash_token(raw_secret),
        is_active=True,
    )
    db.add(ep)
    db.commit()
    db.refresh(ep)
    return {
        "id": ep.id,
        "name": ep.name,
        "target_url": ep.target_url,
        "event_types": ep.event_types,
        "signing_secret": raw_secret,
        "is_active": ep.is_active,
    }


@router.get("/webhooks")
def list_webhooks(current_user: User = Depends(get_current_user), db: Session = Depends(get_db)) -> List[Dict[str, Any]]:
    rows = db.query(WebhookEndpoint).filter(WebhookEndpoint.tenant_id == current_user.tenant_id).all()
    return [
        {
            "id": r.id,
            "name": r.name,
            "target_url": r.target_url,
            "event_types": r.event_types,
            "is_active": r.is_active,
        }
        for r in rows
    ]


@router.post("/webhooks/dispatch")
def dispatch_webhook(
    event_type: str = Body(...),
    payload: Dict[str, Any] = Body(default_factory=dict),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> Dict[str, Any]:
    deliveries = dispatch_tenant_webhook_event(
        db=db,
        tenant_id=current_user.tenant_id,
        event_type=event_type,
        payload=payload,
    )
    db.commit()
    return {
        "dispatched_count": len(deliveries),
        "deliveries": [
            {"id": d.id, "endpoint_id": d.endpoint_id, "signature": d.signature, "status": d.status}
            for d in deliveries
        ],
    }


@router.get("/webhooks/deliveries")
def list_webhook_deliveries(current_user: User = Depends(get_current_user), db: Session = Depends(get_db)) -> List[Dict[str, Any]]:
    rows = (
        db.query(WebhookDelivery)
        .filter(WebhookDelivery.tenant_id == current_user.tenant_id)
        .order_by(WebhookDelivery.created_at.desc())
        .limit(50)
        .all()
    )
    return [
        {
            "id": r.id,
            "endpoint_id": r.endpoint_id,
            "event_type": r.event_type,
            "status": r.status,
            "signature": r.signature,
            "http_status": r.http_status,
        }
        for r in rows
    ]


@router.post("/connectors/weather-sync", status_code=status.HTTP_201_CREATED)
def sync_external_weather(
    region: str = Body(...),
    raw_payload: Dict[str, Any] = Body(...),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> Dict[str, Any]:
    """Normalize and ingest external Open-Meteo style weather payload."""
    try:
        clean = normalize_open_meteo_payload(raw_payload, region=region)
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc

    risk = get_weather_risk_model().predict(
        temperature_c=clean["temperature_c"],
        humidity_pct=clean["humidity_pct"],
        rainfall_mm=clean["rainfall_mm"],
        wind_speed_kmh=clean["wind_speed_kmh"],
    )
    obs = WeatherObservation(
        tenant_id=current_user.tenant_id,
        region=clean["region"],
        temperature_c=clean["temperature_c"],
        humidity_pct=clean["humidity_pct"],
        rainfall_mm=clean["rainfall_mm"],
        wind_speed_kmh=clean["wind_speed_kmh"],
        solar_radiation_mj=clean["solar_radiation_mj"],
        provider=clean["provider"],
        risk_level=risk["risk_level"],
        risk_type=risk["risk_type"],
    )
    db.add(obs)
    db.commit()
    db.refresh(obs)
    return {"id": obs.id, "region": obs.region, "risk_type": obs.risk_type, "risk_level": obs.risk_level}


@router.post("/connectors/market-sync", status_code=status.HTTP_201_CREATED)
def sync_external_market_feed(
    records: List[Dict[str, Any]] = Body(...),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> Dict[str, Any]:
    """Validate and ingest external regional commodity market feed batch."""
    val = ingest_market_feed_records(records)
    for row in val.valid_rows:
        db.add(MarketPrice(tenant_id=current_user.tenant_id, **row))
    db.commit()
    return {
        "ingested": len(val.valid_rows),
        "rejected": len(val.rejected_rows),
        "duplicates_removed": val.duplicates_removed,
        "quality_score": val.quality_score,
    }
