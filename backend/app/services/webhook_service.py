"""HMAC-SHA256 Webhook Signing, Verification, and Delivery Tracking Service."""

from __future__ import annotations

import hashlib
import hmac
import json
from typing import Any, Dict, List

from sqlalchemy.orm import Session

from backend.app.db.models.platform import WebhookDelivery, WebhookEndpoint


def sign_webhook_payload(secret: str, payload: Dict[str, Any]) -> str:
    """Compute HMAC-SHA256 hex digest over canonical JSON webhook payload."""
    canonical = json.dumps(payload, sort_keys=True, separators=(",", ":")).encode("utf-8")
    return hmac.new(secret.encode("utf-8"), canonical, hashlib.sha256).hexdigest()


def verify_webhook_signature(secret: str, payload: Dict[str, Any], signature: str) -> bool:
    """Constant-time verification of a webhook HMAC-SHA256 signature."""
    expected = sign_webhook_payload(secret, payload)
    return hmac.compare_digest(expected, signature)


def dispatch_tenant_webhook_event(
    db: Session,
    tenant_id: str,
    event_type: str,
    payload: Dict[str, Any],
    signing_secret: str = "agricloud-webhook-hmac",
) -> List[WebhookDelivery]:
    """Record signed webhook deliveries for all active matching tenant endpoints."""
    endpoints = (
        db.query(WebhookEndpoint)
        .filter(WebhookEndpoint.tenant_id == tenant_id, WebhookEndpoint.is_active.is_(True))
        .all()
    )
    deliveries: List[WebhookDelivery] = []
    for ep in endpoints:
        if ep.event_types and event_type not in ep.event_types and "*" not in ep.event_types:
            continue
        sig = sign_webhook_payload(signing_secret, payload)
        delivery = WebhookDelivery(
            tenant_id=tenant_id,
            endpoint_id=ep.id,
            event_type=event_type,
            payload=payload,
            signature=sig,
            status="queued_signed",
            http_status=202,
        )
        db.add(delivery)
        deliveries.append(delivery)
    db.flush()
    return deliveries
