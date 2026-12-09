"""Phase 4C Tests: IoT Batch Telemetry, Anomaly Alerts, Device Status & Auto-Irrigation."""

from __future__ import annotations

from uuid import uuid4

from fastapi.testclient import TestClient


def test_iot_batch_alerts_device_update_and_field_summary(client: TestClient) -> None:
    reg = client.post(
        "/api/v1/auth/register",
        json={
            "email": f"iot4_{uuid4().hex[:8]}@agricloud.io",
            "password": "StrongPassword123!",
            "full_name": "IoT Engineer",
            "tenant_name": f"IoTOrg-{uuid4().hex[:4]}",
            "role_name": "farmer",
        },
    )
    headers = {"Authorization": f"Bearer {reg.json()['tokens']['access_token']}"}

    farm = client.post(
        "/api/v1/farms",
        headers=headers,
        json={"name": "SmartSensor Farm", "region": "Karnataka", "total_area_hectares": 20, "latitude": 12.9, "longitude": 77.6},
    ).json()
    field = client.post(
        "/api/v1/fields",
        headers=headers,
        json={
            "farm_id": farm["id"],
            "name": "Drip Zone 1",
            "current_crop": "tomato",
            "boundary_geojson": {"type": "Polygon", "coordinates": [[[77.6, 12.9], [77.61, 12.9], [77.61, 12.91], [77.6, 12.91], [77.6, 12.9]]]},
        },
    ).json()

    dev = client.post(
        "/api/v1/iot/devices",
        headers=headers,
        json={"field_id": field["id"], "device_uid": f"SN-{uuid4().hex[:6]}", "device_type": "multi_probe"},
    ).json()

    upd = client.patch(
        f"/api/v1/iot/devices/{dev['id']}",
        headers=headers,
        json={"battery_pct": 19.0, "status": "maintenance", "firmware_version": "1.3.0"},
    )
    assert upd.status_code == 200
    assert upd.json()["battery_pct"] == 19.0
    assert upd.json()["status"] == "maintenance"

    batch = client.post(
        "/api/v1/iot/telemetry/batch",
        headers=headers,
        json=[
            {"device_id": dev["id"], "metric_name": "soil_moisture", "metric_value": 15.0, "unit": "%"},
            {"device_id": dev["id"], "metric_name": "temperature", "metric_value": 31.5, "unit": "C"},
            {"device_id": dev["id"], "metric_name": "humidity", "metric_value": 52.0, "unit": "%"},
            {"device_id": dev["id"], "metric_name": "soil_moisture", "metric_value": 98.0, "unit": "%"},  # Anomaly
        ],
    )
    assert batch.status_code == 201
    assert batch.json()["ingested"] == 4
    assert batch.json()["anomalies"] >= 1
    assert batch.json()["alerts_created"] >= 1

    summary = client.get(f"/api/v1/iot/fields/{field['id']}/summary", headers=headers)
    assert summary.status_code == 200
    data = summary.json()
    assert data["device_count"] == 1
    assert data["low_battery_devices"] == 1
    assert data["anomaly_count"] >= 1
    assert data["irrigation_recommendation"]["recommended_water_mm"] > 0

    # Malformed batch telemetry element must return 422 validation error, not 500
    bad_batch = client.post(
        "/api/v1/iot/telemetry/batch",
        headers=headers,
        json=[{"device_id": dev["id"], "metric_name": "soil_moisture", "metric_value": "not-a-number", "unit": "%"}],
    )
    assert bad_batch.status_code == 422
