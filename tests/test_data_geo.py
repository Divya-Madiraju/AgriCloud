"""Data Engineering Validation, Ingestion, and Geospatial Service Tests."""

from __future__ import annotations

import pytest

from backend.app.core.exceptions import AgriCloudError
from backend.app.services.geo_service import (
    compute_centroid,
    compute_polygon_area_hectares,
    haversine_km,
    validate_polygon_geojson,
)
from data_engineering.ingestion import ingest_soil_records, parse_csv_bytes, parse_json_bytes


def test_soil_ingestion_dedup_imputation_and_quality() -> None:
    csv_data = (
        b"nitrogen_n,phosphorus_p,potassium_k,ph\n"
        b"80,45,40,6.5\n"
        b"80,45,40,6.5\n"
        b"95,50,45,15.0\n"
        b",40,40,6.2\n"
    )
    rows = parse_csv_bytes(csv_data)
    res = ingest_soil_records(rows)
    assert len(res.valid_rows) == 1
    assert res.duplicates_removed == 1
    assert len(res.rejected_rows) == 2
    assert res.missing_values_imputed >= 1
    assert 0.0 <= res.quality_score <= 1.0


def test_json_ingestion() -> None:
    raw = b'{"records": [{"nitrogen_n": 70, "phosphorus_p": 35, "potassium_k": 40, "ph": 6.4}]}'
    rows = parse_json_bytes(raw)
    res = ingest_soil_records(rows)
    assert len(res.valid_rows) == 1


def test_geospatial_polygon_and_distance() -> None:
    geojson = {
        "type": "Polygon",
        "coordinates": [[[75.85, 30.90], [75.86, 30.90], [75.86, 30.91], [75.85, 30.91], [75.85, 30.90]]],
    }
    ring = validate_polygon_geojson(geojson)
    area = compute_polygon_area_hectares(ring)
    clat, clon = compute_centroid(ring)
    assert area > 50.0
    assert 30.90 <= clat <= 30.91
    assert 75.85 <= clon <= 75.86
    assert haversine_km(30.90, 75.85, 30.91, 75.86) > 1.0

    with pytest.raises(AgriCloudError):
        validate_polygon_geojson({"type": "Point", "coordinates": [75.85, 30.90]})


def test_soil_bulk_upload_malformed_json_and_csv_return_422(client) -> None:
    from uuid import uuid4

    reg = client.post(
        "/api/v1/auth/register",
        json={
            "email": f"soilval_{uuid4().hex[:6]}@agricloud.io",
            "password": "StrongPassword123!",
            "full_name": "Soil Tester",
            "tenant_name": f"SoilOrg-{uuid4().hex[:4]}",
            "role_name": "farmer",
        },
    )
    headers = {"Authorization": f"Bearer {reg.json()['tokens']['access_token']}"}
    farm = client.post(
        "/api/v1/farms",
        headers=headers,
        json={"name": "Soil Farm", "region": "Punjab", "total_area_hectares": 10, "latitude": 30.9, "longitude": 75.8},
    ).json()
    field = client.post(
        "/api/v1/fields",
        headers=headers,
        json={
            "farm_id": farm["id"],
            "name": "Soil Plot",
            "boundary_geojson": {"type": "Polygon", "coordinates": [[[75.8, 30.9], [75.81, 30.9], [75.81, 30.91], [75.8, 30.91], [75.8, 30.9]]]},
        },
    ).json()

    bad_json = client.post(
        f"/api/v1/soil/samples/bulk-upload?field_id={field['id']}",
        headers=headers,
        files={"file": ("broken.json", b"{not valid json", "application/json")},
    )
    assert bad_json.status_code == 422
    assert "Invalid soil upload payload" in bad_json.json()["detail"]

    bad_utf8 = client.post(
        f"/api/v1/soil/samples/bulk-upload?field_id={field['id']}",
        headers=headers,
        files={"file": ("broken.csv", b"\xff\xfe\x00\x80", "text/csv")},
    )
    assert bad_utf8.status_code == 422
