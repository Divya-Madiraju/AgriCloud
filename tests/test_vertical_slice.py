"""End-to-End Integration Tests across all 30 AgriCloud Modules."""

from __future__ import annotations

import io
from datetime import date, timedelta
from uuid import uuid4

from fastapi.testclient import TestClient
from PIL import Image


def _make_leaf_png() -> bytes:
    img = Image.new("RGB", (64, 64), color=(45, 165, 50))
    buf = io.BytesIO()
    img.save(buf, format="PNG")
    return buf.getvalue()


def test_complete_agricultural_lifecycle_vertical_slice(client: TestClient) -> None:
    # 1. Register admin/agronomist user
    email = f"e2e_{uuid4().hex[:8]}@agricloud.io"
    reg = client.post(
        "/api/v1/auth/register",
        json={
            "email": email,
            "password": "EnterprisePassword123!",
            "full_name": "Dr. Maya Verma",
            "tenant_name": "AgriE2EOrg",
            "role_name": "admin",
            "region": "Punjab",
        },
    )
    assert reg.status_code == 201
    headers = {"Authorization": f"Bearer {reg.json()['tokens']['access_token']}"}

    # 2. Farmer profile
    farmer = client.post(
        "/api/v1/farmers",
        headers=headers,
        json={"full_name": "Harpreet Singh", "region": "Punjab", "experience_years": 14},
    )
    assert farmer.status_code == 201

    # 3. Farm & GeoJSON Field
    farm = client.post(
        "/api/v1/farms",
        headers=headers,
        json={
            "name": "Sutlej Precision Estate",
            "farmer_id": farmer.json()["id"],
            "region": "Punjab",
            "total_area_hectares": 40.0,
            "latitude": 30.901,
            "longitude": 75.857,
        },
    )
    assert farm.status_code == 201
    farm_id = farm.json()["id"]

    field = client.post(
        "/api/v1/fields",
        headers=headers,
        json={
            "farm_id": farm_id,
            "name": "North Paddy Plot",
            "soil_type": "alluvial_loam",
            "boundary_geojson": {
                "type": "Polygon",
                "coordinates": [[[75.857, 30.901], [75.862, 30.901], [75.862, 30.906], [75.857, 30.906], [75.857, 30.901]]],
            },
        },
    )
    assert field.status_code == 201
    field_id = field.json()["id"]
    assert field.json()["area_hectares"] > 0

    # 4. Soil Sample + Bulk CSV Upload
    soil = client.post(
        "/api/v1/soil/samples",
        headers=headers,
        json={
            "field_id": field_id,
            "nitrogen_n": 82.0,
            "phosphorus_p": 48.0,
            "potassium_k": 43.0,
            "ph": 6.4,
        },
    )
    assert soil.status_code == 201
    assert soil.json()["fertility_class"] in {"low", "medium", "high"}

    csv_bytes = b"nitrogen_n,phosphorus_p,potassium_k,ph\n90,50,45,6.5\n90,50,45,6.5\n"
    bulk = client.post(
        f"/api/v1/soil/samples/bulk-upload?field_id={field_id}",
        headers=headers,
        files={"file": ("soil.csv", csv_bytes, "text/csv")},
    )
    assert bulk.status_code == 200
    assert bulk.json()["inserted"] == 1
    assert bulk.json()["duplicates_removed"] == 1

    # 5. AI Crop Recommendation (uses latest soil sample automatically)
    rec = client.post(
        "/api/v1/crops/recommend",
        headers=headers,
        json={"field_id": field_id, "temperature_c": 24.5, "humidity_pct": 82.0, "rainfall_mm": 225.0},
    )
    assert rec.status_code == 200
    assert rec.json()["recommended_crop"]
    assert len(rec.json()["candidates"]) >= 1

    # 6. Weather Risk + Notification trigger
    weather = client.post(
        "/api/v1/weather/observations",
        headers=headers,
        json={"farm_id": farm_id, "region": "Punjab", "temperature_c": 41.5, "humidity_pct": 22.0, "rainfall_mm": 0.0},
    )
    assert weather.status_code == 201
    assert weather.json()["risk_level"] in {"low", "moderate", "high"}

    # 7. Disease Vision (PyTorch) & Pest Assessment
    dis = client.post(
        "/api/v1/disease/detect",
        headers=headers,
        data={"field_id": field_id, "crop_name": "rice"},
        files={"image": ("leaf.png", _make_leaf_png(), "image/png")},
    )
    assert dis.status_code == 201
    assert dis.json()["predicted_disease"]

    pest = client.post(
        "/api/v1/pests/assess",
        headers=headers,
        json={"field_id": field_id, "crop_name": "rice", "trap_count": 18, "leaf_damage_pct": 15.0},
    )
    assert pest.status_code == 201

    # 8. Smart Irrigation & Fertilizer
    irr = client.post(
        "/api/v1/irrigation/schedule",
        headers=headers,
        json={"field_id": field_id, "crop_name": "rice", "soil_moisture_pct": 22.0},
    )
    assert irr.status_code == 201
    assert irr.json()["et0_mm_day"] > 0

    fert = client.post(
        "/api/v1/fertilizer/recommend",
        headers=headers,
        json={"field_id": field_id, "crop_name": "rice", "target_yield_t_ha": 5.2},
    )
    assert fert.status_code == 201
    assert fert.json()["nitrogen_kg_ha"] >= 10.0

    # 9. Satellite & Geospatial Proximity
    sat = client.post(
        "/api/v1/satellite/observations",
        headers=headers,
        json={"field_id": field_id, "red_band": 0.07, "nir_band": 0.51},
    )
    assert sat.status_code == 201
    assert sat.json()["ndvi"] > 0.5

    nearby = client.get("/api/v1/satellite/geospatial/nearby-fields?lat=30.901&lon=75.857&radius_km=10", headers=headers)
    assert nearby.status_code == 200
    assert len(nearby.json()) >= 1

    # 10. Yield Prediction & Harvest Plan
    yld = client.post(
        "/api/v1/yield/predict",
        headers=headers,
        json={"field_id": field_id, "crop_name": "rice", "ndvi_mean": 0.72},
    )
    assert yld.status_code == 201
    assert yld.json()["predicted_yield_t_ha"] > 0

    harv = client.post(
        "/api/v1/harvest/plans",
        headers=headers,
        json={"field_id": field_id, "crop_name": "rice", "planned_date": str(date.today() + timedelta(days=40))},
    )
    assert harv.status_code == 201

    # 11. Market Forecast, Supply Chain, Finance, Insurance, Subsidies
    mkt = client.get("/api/v1/market/forecast/wheat?horizon_days=7", headers=headers)
    assert mkt.status_code == 200
    assert len(mkt.json()["forecast"]) == 7

    sup = client.post(
        "/api/v1/supply/suppliers",
        headers=headers,
        json={"name": "AgriInputs Co", "category": "fertilizer", "region": "Punjab", "contact_email": "sales@agriinputs.io"},
    )
    assert sup.status_code == 201

    fin = client.post(
        "/api/v1/finance/transactions",
        headers=headers,
        json={"farm_id": farm_id, "tx_type": "income", "category": "harvest_sale", "amount": 5500.0},
    )
    assert fin.status_code == 201

    ins = client.post(
        "/api/v1/insurance/policies",
        headers=headers,
        json={"farm_id": farm_id, "provider": "AgriShield", "coverage_type": "weather_index", "coverage_amount": 25000.0},
    )
    assert ins.status_code == 201

    subs = client.get(f"/api/v1/subsidies/schemes?farm_id={farm_id}", headers=headers)
    assert subs.status_code == 200
    assert len(subs.json()) >= 1

    # 12. AI Assistant RAG, IoT Telemetry, MLOps, Reports & Research
    rag = client.post(
        "/api/v1/assistant/query",
        headers=headers,
        json={"question": "How should I manage nitrogen split application and drip ET0?", "field_id": field_id},
    )
    assert rag.status_code == 200
    assert rag.json()["field_context_used"] is True

    dev = client.post(
        "/api/v1/iot/devices",
        headers=headers,
        json={"field_id": field_id, "device_uid": f"UID-{uuid4().hex[:6]}", "device_type": "soil_probe"},
    )
    assert dev.status_code == 201

    tel = client.post(
        "/api/v1/iot/telemetry",
        headers=headers,
        json={"device_id": dev.json()["id"], "metric_name": "soil_moisture", "metric_value": 28.5, "unit": "%"},
    )
    assert tel.status_code == 201
    assert tel.json()["is_anomaly"] is False

    models = client.get("/api/v1/mlops/models", headers=headers)
    assert models.status_code == 200
    assert len(models.json()) == 18

    drift = client.post(
        "/api/v1/mlops/drift-check",
        headers=headers,
        json={"model_name": "crop_recommendation", "reference_values": [1, 2, 3, 4, 5, 6, 7], "current_values": [10, 11, 12, 13, 14, 15, 16]},
    )
    assert drift.status_code == 200
    assert drift.json()["drift_detected"] is True

    rep = client.post("/api/v1/reports/generate", headers=headers)
    assert rep.status_code == 200
    assert rep.json()["payload"]["farms"] >= 1
