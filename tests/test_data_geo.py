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
