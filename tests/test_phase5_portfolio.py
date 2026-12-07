"""Phase 5A Tests: Enterprise Farm Portfolio, Multi-Farm Comparison, Profitability & Supply Optimization."""

from __future__ import annotations

from uuid import uuid4

from fastapi.testclient import TestClient


def test_enterprise_portfolio_comparison_profitability_and_supply(client: TestClient) -> None:
    reg = client.post(
        "/api/v1/auth/register",
        json={
            "email": f"ent5_{uuid4().hex[:8]}@agricloud.io",
            "password": "StrongPassword123!",
            "full_name": "Enterprise Director",
            "tenant_name": f"EntAgri-{uuid4().hex[:4]}",
            "role_name": "business",
        },
    )
    assert reg.status_code == 201
    headers = {"Authorization": f"Bearer {reg.json()['tokens']['access_token']}"}

    # Create two farms with fields, soil, satellite, yield, finance, inventory, and weather
    f1 = client.post(
        "/api/v1/farms",
        headers=headers,
        json={"name": "Alpha Valley Farm", "region": "Punjab", "total_area_hectares": 30, "latitude": 30.9, "longitude": 75.8},
    ).json()
    f2 = client.post(
        "/api/v1/farms",
        headers=headers,
        json={"name": "Beta Ridge Farm", "region": "Maharashtra", "total_area_hectares": 18, "latitude": 19.9, "longitude": 75.3},
    ).json()

    fld1 = client.post(
        "/api/v1/fields",
        headers=headers,
        json={
            "farm_id": f1["id"],
            "name": "Alpha Block 1",
            "boundary_geojson": {"type": "Polygon", "coordinates": [[[75.8, 30.9], [75.81, 30.9], [75.81, 30.91], [75.8, 30.91], [75.8, 30.9]]]},
        },
    ).json()

    client.post("/api/v1/soil/samples", headers=headers, json={"field_id": fld1["id"], "nitrogen_n": 95, "phosphorus_p": 55, "potassium_k": 55, "ph": 6.5})
    client.post("/api/v1/satellite/observations", headers=headers, json={"field_id": fld1["id"], "red_band": 0.06, "nir_band": 0.56})
    client.post("/api/v1/yield/predict", headers=headers, json={"field_id": fld1["id"], "crop_name": "wheat", "ndvi_mean": 0.74})
    client.post("/api/v1/finance/transactions", headers=headers, json={"farm_id": f1["id"], "tx_type": "income", "category": "grain", "amount": 12000})
    client.post("/api/v1/finance/transactions", headers=headers, json={"farm_id": f1["id"], "tx_type": "expense", "category": "inputs", "amount": 4000})

    client.post(
        "/api/v1/supply/inventory",
        headers=headers,
        json={"sku": "NPK-19", "name": "NPK 19-19-19", "category": "fertilizer", "quantity": 10, "unit_price": 25, "reorder_threshold": 30},
    )
    client.post("/api/v1/weather/observations", headers=headers, json={"region": "Punjab", "temperature_c": 41.0, "humidity_pct": 22.0, "rainfall_mm": 0.0})

    portfolio = client.get("/api/v1/enterprise/portfolio", headers=headers)
    assert portfolio.status_code == 200
    p_data = portfolio.json()
    assert p_data["farm_count"] == 2
    assert p_data["total_area_hectares"] == 48.0
    assert p_data["financials"]["net_margin_usd"] == 8000.0
    assert p_data["financials"]["portfolio_roi_pct"] == 200.0

    comp = client.get("/api/v1/enterprise/farms/compare", headers=headers)
    assert comp.status_code == 200
    assert len(comp.json()) == 2
    assert comp.json()[0]["farm_id"] == f1["id"]

    prof = client.post("/api/v1/enterprise/profitability-forecast", headers=headers, json={"area_hectares": 48.0})
    assert prof.status_code == 200
    assert len(prof.json()["scenarios"]) == 5
    assert prof.json()["recommended_most_profitable_crop"]

    sup = client.get("/api/v1/enterprise/supply-optimization", headers=headers)
    assert sup.status_code == 200
    assert sup.json()["low_stock_sku_count"] == 1
    assert sup.json()["reorder_recommendations"][0]["suggested_order_qty"] == 80.0

    wx = client.get("/api/v1/enterprise/weather-risk-summary", headers=headers)
    assert wx.status_code == 200
    assert wx.json()["high_risk_events"] == 1

    rep = client.get("/api/v1/enterprise/predictive-report", headers=headers)
    assert rep.status_code == 200
    assert rep.json()["top_performing_farm"]["farm_id"] == f1["id"]
