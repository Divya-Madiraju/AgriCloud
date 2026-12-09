"""Phase 4B Tests: Satellite Time-Series, Vegetation Anomalies & Multi-Field Comparison."""

from __future__ import annotations

from datetime import datetime, timedelta, timezone
from uuid import uuid4

from fastapi.testclient import TestClient


def test_satellite_batch_ingest_timeseries_and_field_comparison(client: TestClient) -> None:
    reg = client.post(
        "/api/v1/auth/register",
        json={
            "email": f"sat4_{uuid4().hex[:8]}@agricloud.io",
            "password": "StrongPassword123!",
            "full_name": "Remote Sensing Lead",
            "tenant_name": f"SatOrg-{uuid4().hex[:4]}",
            "role_name": "agronomist",
        },
    )
    headers = {"Authorization": f"Bearer {reg.json()['tokens']['access_token']}"}

    farm = client.post(
        "/api/v1/farms",
        headers=headers,
        json={"name": "Indus Imagery Estate", "region": "Punjab", "total_area_hectares": 60, "latitude": 30.9, "longitude": 75.8},
    ).json()

    f1 = client.post(
        "/api/v1/fields",
        headers=headers,
        json={
            "farm_id": farm["id"],
            "name": "Plot Alpha",
            "current_crop": "wheat",
            "boundary_geojson": {"type": "Polygon", "coordinates": [[[75.8, 30.9], [75.81, 30.9], [75.81, 30.91], [75.8, 30.91], [75.8, 30.9]]]},
        },
    ).json()
    f2 = client.post(
        "/api/v1/fields",
        headers=headers,
        json={
            "farm_id": farm["id"],
            "name": "Plot Beta",
            "current_crop": "maize",
            "boundary_geojson": {"type": "Polygon", "coordinates": [[[75.82, 30.9], [75.83, 30.9], [75.83, 30.91], [75.82, 30.91], [75.82, 30.9]]]},
        },
    ).json()

    now = datetime.now(timezone.utc)
    scenes = [
        {"red_band": 0.07, "nir_band": 0.52, "captured_at": (now - timedelta(days=14)).isoformat()},
        {"red_band": 0.08, "nir_band": 0.50, "captured_at": (now - timedelta(days=7)).isoformat()},
        {"red_band": 0.25, "nir_band": 0.32, "captured_at": now.isoformat()},  # Sharp vegetation drop
    ]
    batch = client.post(f"/api/v1/satellite/fields/{f1['id']}/batch-ingest", headers=headers, json=scenes)
    assert batch.status_code == 201
    assert batch.json()["ingested_count"] == 3
    assert batch.json()["anomalies_flagged"] >= 1

    ts = client.get(f"/api/v1/satellite/fields/{f1['id']}/timeseries", headers=headers)
    assert ts.status_code == 200
    assert ts.json()["observation_count"] == 3
    assert ts.json()["anomaly_count"] >= 1
    assert ts.json()["health_status"] == "stressed"

    # Healthy observation on Plot Beta
    client.post(
        "/api/v1/satellite/observations",
        headers=headers,
        json={"field_id": f2["id"], "red_band": 0.06, "nir_band": 0.55},
    )

    comp = client.get("/api/v1/satellite/geospatial/compare", headers=headers)
    assert comp.status_code == 200
    assert len(comp.json()) == 2
    assert comp.json()[0]["field_id"] == f2["id"]

    # Out-of-bounds reflectance or invalid ISO timestamp must fail cleanly with 422
    bad_band = client.post(
        f"/api/v1/satellite/fields/{f1['id']}/batch-ingest",
        headers=headers,
        json=[{"red_band": 1.8, "nir_band": 0.5}],
    )
    assert bad_band.status_code == 422
    bad_ts = client.post(
        f"/api/v1/satellite/fields/{f1['id']}/batch-ingest",
        headers=headers,
        json=[{"red_band": 0.1, "nir_band": 0.5, "captured_at": "invalid-date"}],
    )
    assert bad_ts.status_code == 422
