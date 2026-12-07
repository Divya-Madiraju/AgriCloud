"""Tests for Module 26 Integration Hub: Signed Webhooks and External Weather/Market Connectors."""

from __future__ import annotations

from uuid import uuid4

import pytest
from fastapi.testclient import TestClient

from backend.app.services.webhook_service import sign_webhook_payload, verify_webhook_signature
from data_engineering.connectors.market_connector import ingest_market_feed_records
from data_engineering.connectors.weather_connector import normalize_open_meteo_payload


def test_webhook_hmac_signing_and_verification() -> None:
    payload = {"event": "soil.alert", "field_id": "fld-1", "ph": 4.9}
    sig = sign_webhook_payload("secret-key-123", payload)
    assert verify_webhook_signature("secret-key-123", payload, sig) is True
    assert verify_webhook_signature("wrong-key", payload, sig) is False
    assert verify_webhook_signature("secret-key-123", {"event": "tampered"}, sig) is False


def test_weather_and_market_connectors() -> None:
    norm = normalize_open_meteo_payload(
        {"current": {"temperature_2m": 29.4, "relative_humidity_2m": 66.0, "precipitation": 3.2, "wind_speed_10m": 11.5}},
        region="Maharashtra",
    )
    assert norm["region"] == "Maharashtra"
    assert norm["temperature_c"] == 29.4
    assert norm["rainfall_mm"] == 3.2

    with pytest.raises(ValueError):
        normalize_open_meteo_payload({"current": {"temperature_2m": 120.0}}, region="Invalid")

    mkt = ingest_market_feed_records(
        [
            {"commodity": "Wheat", "market_hub": "Karnal", "price_per_tonne": 252.0},
            {"commodity": "Wheat", "market_hub": "Karnal", "price_per_tonne": 252.0},
            {"commodity": "Rice", "market_hub": "Amritsar", "price_per_tonne": -10.0},
        ]
    )
    assert len(mkt.valid_rows) == 1
    assert mkt.duplicates_removed == 1
    assert len(mkt.rejected_rows) == 1


def test_integration_hub_api_webhooks_and_connectors(client: TestClient) -> None:
    reg = client.post(
        "/api/v1/auth/register",
        json={
            "email": f"int_{uuid4().hex[:8]}@agricloud.io",
            "password": "StrongPassword123!",
            "full_name": "Integration Lead",
            "tenant_name": f"IntOrg-{uuid4().hex[:4]}",
            "role_name": "admin",
        },
    )
    headers = {"Authorization": f"Bearer {reg.json()['tokens']['access_token']}"}

    bad_url = client.post(
        "/api/v1/integrations/webhooks",
        headers=headers,
        json={"name": "Bad Hook", "target_url": "ftp://invalid.local/hook"},
    )
    assert bad_url.status_code == 422

    ep = client.post(
        "/api/v1/integrations/webhooks",
        headers=headers,
        json={"name": "ERP Alerts", "target_url": "https://erp.example.com/webhooks/agri", "event_types": ["weather.alert"]},
    )
    assert ep.status_code == 201
    assert ep.json()["signing_secret"].startswith("whsec_")
    assert len(client.get("/api/v1/integrations/webhooks", headers=headers).json()) == 1

    # Dispatch matching and non-matching events
    miss = client.post(
        "/api/v1/integrations/webhooks/dispatch",
        headers=headers,
        json={"event_type": "other.event", "payload": {"ok": True}},
    )
    assert miss.json()["dispatched_count"] == 0

    hit = client.post(
        "/api/v1/integrations/webhooks/dispatch",
        headers=headers,
        json={"event_type": "weather.alert", "payload": {"region": "Punjab", "risk": "heatwave"}},
    )
    assert hit.status_code == 200
    assert hit.json()["dispatched_count"] == 1
    assert len(client.get("/api/v1/integrations/webhooks/deliveries", headers=headers).json()) == 1

    # Sync weather and market feeds via connector endpoints
    wsync = client.post(
        "/api/v1/integrations/connectors/weather-sync",
        headers=headers,
        json={"region": "Punjab", "raw_payload": {"current": {"temperature_2m": 39.5, "relative_humidity_2m": 24.0, "precipitation": 0.0}}},
    )
    assert wsync.status_code == 201
    assert wsync.json()["region"] == "Punjab"

    msync = client.post(
        "/api/v1/integrations/connectors/market-sync",
        headers=headers,
        json=[
            {"commodity": "Maize", "market_hub": "Davangere", "price_per_tonne": 222.0},
            {"commodity": "Soybean", "market_hub": "Indore", "price_per_tonne": 490.0},
        ],
    )
    assert msync.status_code == 201
    assert msync.json()["ingested"] == 2
