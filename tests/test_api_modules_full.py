"""Comprehensive API Router Tests covering all 30 AgriCloud Modules & Edge Cases."""

from __future__ import annotations

from datetime import date, timedelta
from uuid import uuid4

from fastapi.testclient import TestClient


def _auth_headers(client: TestClient, role: str = "admin") -> tuple[dict, str]:
    email = f"mod_{uuid4().hex[:8]}@agricloud.io"
    reg = client.post(
        "/api/v1/auth/register",
        json={
            "email": email,
            "password": "StrongPassword123!",
            "full_name": f"Module {role}",
            "tenant_name": f"Org-{uuid4().hex[:5]}",
            "role_name": role,
            "region": "South Asia",
        },
    )
    assert reg.status_code == 201
    data = reg.json()
    return {"Authorization": f"Bearer {data['tokens']['access_token']}"}, data["tokens"]["refresh_token"]


def _setup_farm_and_field(client: TestClient, headers: dict) -> tuple[str, str]:
    farm = client.post(
        "/api/v1/farms",
        headers=headers,
        json={
            "name": "Delta Ag Estate",
            "region": "Punjab",
            "total_area_hectares": 32.0,
            "latitude": 30.91,
            "longitude": 75.86,
        },
    ).json()
    field = client.post(
        "/api/v1/fields",
        headers=headers,
        json={
            "farm_id": farm["id"],
            "name": "Block C",
            "boundary_geojson": {
                "type": "Polygon",
                "coordinates": [[[75.86, 30.91], [75.865, 30.91], [75.865, 30.915], [75.86, 30.915], [75.86, 30.91]]],
            },
        },
    ).json()
    return farm["id"], field["id"]


def test_auth_api_keys_logout_role_update_and_errors(client: TestClient) -> None:
    headers, refresh_tok = _auth_headers(client, role="admin")

    # Bad login
    bad_login = client.post("/api/v1/auth/login", json={"email": "nobody@agricloud.io", "password": "wrong"})
    assert bad_login.status_code == 401

    # Invalid role registration
    bad_role = client.post(
        "/api/v1/auth/register",
        json={"email": f"bad_{uuid4().hex[:6]}@a.io", "password": "StrongPassword123!", "full_name": "Bad", "role_name": "superuser"},
    )
    assert bad_role.status_code == 422

    # Create API key
    key_res = client.post("/api/v1/auth/api-keys", headers=headers, json={"name": "Partner Sync", "scopes": ["read", "ingest"]})
    assert key_res.status_code == 201
    assert key_res.json()["api_key"].startswith("agri_")

    # Audit logs
    logs = client.get("/api/v1/auth/audit-logs", headers=headers)
    assert logs.status_code == 200
    assert logs.json()["total"] >= 1

    # Role update on self
    me = client.get("/api/v1/auth/me", headers=headers).json()
    upd = client.patch(f"/api/v1/auth/users/{me['id']}/role", headers=headers, json={"role_name": "agronomist"})
    assert upd.status_code == 200
    assert upd.json()["role_name"] == "agronomist"

    # Logout revokes refresh token
    out = client.post("/api/v1/auth/logout", headers=headers, json={"refresh_token": refresh_tok})
    assert out.status_code == 200
    re_refresh = client.post("/api/v1/auth/refresh", json={"refresh_token": refresh_tok})
    assert re_refresh.status_code == 401


def test_farmers_farms_fields_and_crop_cycles_listings(client: TestClient) -> None:
    headers, _ = _auth_headers(client, role="farmer")
    farmer = client.post(
        "/api/v1/farmers",
        headers=headers,
        json={"full_name": "Meera Devi", "region": "Maharashtra", "experience_years": 9},
    )
    assert farmer.status_code == 201
    fid = farmer.json()["id"]

    farmers_list = client.get("/api/v1/farmers?region=Maharashtra", headers=headers)
    assert farmers_list.status_code == 200
    assert farmers_list.json()["total"] == 1

    assert client.get(f"/api/v1/farmers/{fid}", headers=headers).status_code == 200
    assert client.get("/api/v1/farmers/nonexistent", headers=headers).status_code == 404

    farm_id, field_id = _setup_farm_and_field(client, headers)
    assert client.get("/api/v1/farms?region=Punjab", headers=headers).json()["total"] == 1
    assert client.get(f"/api/v1/farms/{farm_id}", headers=headers).status_code == 200
    assert client.get(f"/api/v1/fields?farm_id={farm_id}", headers=headers).json()["total"] == 1

    cycle = client.post(
        "/api/v1/crop-cycles",
        headers=headers,
        json={"field_id": field_id, "crop_name": "wheat", "sowing_date": str(date.today())},
    )
    assert cycle.status_code == 201
    cycles = client.get(f"/api/v1/crop-cycles?field_id={field_id}", headers=headers)
    assert cycles.status_code == 200
    assert cycles.json()["total"] == 1


def test_supply_chain_equipment_market_finance_subsidy_endpoints(client: TestClient) -> None:
    headers, _ = _auth_headers(client, role="business")
    farm_id, _ = _setup_farm_and_field(client, headers)

    # Suppliers, inventory, orders, equipment
    sup = client.post(
        "/api/v1/supply/suppliers",
        headers=headers,
        json={"name": "GreenSeeds Ltd", "category": "seeds", "region": "Punjab", "contact_email": "hi@greenseeds.io"},
    )
    assert sup.status_code == 201
    assert len(client.get("/api/v1/supply/suppliers", headers=headers).json()) == 1

    inv = client.post(
        "/api/v1/supply/inventory",
        headers=headers,
        json={"supplier_id": sup.json()["id"], "sku": "SEED-WHT-01", "name": "HD-2967 Wheat Seed", "category": "seeds", "quantity": 15.0, "unit_price": 4.2, "reorder_threshold": 20.0},
    )
    assert inv.status_code == 201
    assert inv.json()["low_stock"] is True
    assert len(client.get("/api/v1/supply/inventory", headers=headers).json()) == 1

    order = client.post(
        "/api/v1/supply/orders",
        headers=headers,
        json={"supplier_id": sup.json()["id"], "item_name": "HD-2967 Wheat Seed", "quantity": 200.0, "total_amount": 840.0},
    )
    assert order.status_code == 201
    assert len(client.get("/api/v1/supply/orders", headers=headers).json()) == 1

    eq = client.post(
        "/api/v1/equipment",
        headers=headers,
        json={"farm_id": farm_id, "name": "John Deere 5050D", "equipment_type": "tractor", "hours_operated": 420.5},
    )
    assert eq.status_code == 201
    assert len(client.get("/api/v1/equipment", headers=headers).json()) == 1

    # Market prices CRUD
    mp = client.post(
        "/api/v1/market/prices",
        headers=headers,
        json={"commodity": "wheat", "market_hub": "Ludhiana Mandi", "region": "Punjab", "price_per_tonne": 258.5},
    )
    assert mp.status_code == 201
    assert client.get("/api/v1/market/prices?commodity=wheat", headers=headers).json()["total"] == 1

    # Finance summary & profitability
    client.post("/api/v1/finance/transactions", headers=headers, json={"farm_id": farm_id, "tx_type": "income", "category": "sale", "amount": 9000.0})
    client.post("/api/v1/finance/transactions", headers=headers, json={"farm_id": farm_id, "tx_type": "expense", "category": "seed", "amount": 1500.0})
    fin = client.get("/api/v1/finance/summary", headers=headers).json()
    assert fin["net_margin_usd"] == 7500.0

    prof = client.get("/api/v1/finance/profitability?area_hectares=10&expected_yield_t_ha=4.5&price_per_tonne=260&input_cost_per_ha=500", headers=headers)
    assert prof.status_code == 200
    assert prof.json()["net_profit_usd"] == 6700.0

    # Insurance & Subsidies apply
    ins = client.post("/api/v1/insurance/policies", headers=headers, json={"farm_id": farm_id, "provider": "CropGuard", "coverage_type": "yield", "coverage_amount": 20000})
    assert ins.status_code == 201
    assert len(client.get("/api/v1/insurance/policies", headers=headers).json()) == 1

    schemes = client.get(f"/api/v1/subsidies/schemes?farm_id={farm_id}", headers=headers).json()
    assert len(schemes) >= 1
    applied = client.post(f"/api/v1/subsidies/apply/{schemes[0]['id']}?farm_id={farm_id}", headers=headers)
    assert applied.status_code == 201
    assert applied.json()["status"] == "submitted"


def test_listings_knowledge_research_iot_data_and_metrics(client: TestClient) -> None:
    headers, _ = _auth_headers(client, role="researcher")
    farm_id, field_id = _setup_farm_and_field(client, headers)

    # Catalog & missing soil 422
    catalog = client.get("/api/v1/crops/catalog", headers=headers)
    assert catalog.status_code == 200
    assert len(catalog.json()) >= 10
    assert client.post("/api/v1/crops/recommend", headers=headers, json={"field_id": field_id}).status_code == 422

    # Knowledge articles
    kb = client.get("/api/v1/knowledge/articles?category=soil", headers=headers)
    assert kb.status_code == 200
    assert len(kb.json()) >= 1

    # Research experiments
    exp = client.post(
        "/api/v1/research/experiments",
        headers=headers,
        json={"title": "Drip vs Flood Rice", "hypothesis": "Drip reduces water by 35%", "crop_name": "rice"},
    )
    assert exp.status_code == 201
    assert len(client.get("/api/v1/research/experiments", headers=headers).json()) == 1

    # Weather, irrigation, fertilizer, satellite, yield, harvest, disease, pest, soil listings
    client.post("/api/v1/weather/observations", headers=headers, json={"region": "Punjab", "temperature_c": 1.0, "humidity_pct": 80, "rainfall_mm": 0})
    assert client.get("/api/v1/weather/observations?region=Punjab", headers=headers).json()["total"] == 1
    assert len(client.get("/api/v1/notifications", headers=headers).json()) >= 1

    client.post("/api/v1/soil/samples", headers=headers, json={"field_id": field_id, "nitrogen_n": 75, "phosphorus_p": 42, "potassium_k": 40, "ph": 6.4})
    assert client.get(f"/api/v1/soil/samples?field_id={field_id}", headers=headers).json()["total"] == 1

    client.post("/api/v1/irrigation/schedule", headers=headers, json={"field_id": field_id, "crop_name": "wheat"})
    assert client.get("/api/v1/irrigation/schedules", headers=headers).json()["total"] == 1

    client.post("/api/v1/fertilizer/recommend", headers=headers, json={"field_id": field_id, "crop_name": "wheat"})
    assert client.get("/api/v1/fertilizer/records", headers=headers).json()["total"] == 1

    client.post("/api/v1/satellite/observations", headers=headers, json={"field_id": field_id, "red_band": 0.08, "nir_band": 0.49})
    assert client.get(f"/api/v1/satellite/observations?field_id={field_id}", headers=headers).json()["total"] == 1

    client.post("/api/v1/yield/predict", headers=headers, json={"field_id": field_id, "crop_name": "wheat"})
    assert client.get("/api/v1/yield/predictions", headers=headers).json()["total"] == 1

    client.post("/api/v1/harvest/plans", headers=headers, json={"field_id": field_id, "crop_name": "wheat", "planned_date": str(date.today() + timedelta(days=20))})
    assert client.get("/api/v1/harvest/plans", headers=headers).json()["total"] == 1

    assert client.get("/api/v1/disease/detections", headers=headers).json()["total"] == 0
    assert client.get("/api/v1/pests/observations", headers=headers).json()["total"] == 0

    # IoT device duplicate UID check & telemetry listing
    uid = f"DEV-{uuid4().hex[:6]}"
    dev = client.post("/api/v1/iot/devices", headers=headers, json={"field_id": field_id, "device_uid": uid, "device_type": "moisture"})
    assert dev.status_code == 201
    dup = client.post("/api/v1/iot/devices", headers=headers, json={"field_id": field_id, "device_uid": uid, "device_type": "moisture"})
    assert dup.status_code == 409
    assert len(client.get("/api/v1/iot/devices", headers=headers).json()) == 1

    client.post("/api/v1/iot/telemetry", headers=headers, json={"device_id": dev.json()["id"], "metric_name": "soil_moisture", "metric_value": 97.5, "unit": "%"})
    tel_list = client.get("/api/v1/iot/telemetry", headers=headers).json()
    assert len(tel_list) == 1
    assert tel_list[0]["is_anomaly"] is True

    # Data engineering catalog
    cat = client.get("/api/v1/data-engineering/catalog", headers=headers)
    assert cat.status_code == 200
    assert len(cat.json()["airflow_dags"]) == 3

    # Prometheus /metrics and WebSocket /ws/telemetry
    metrics = client.get("/metrics")
    assert metrics.status_code == 200
    assert "agricloud_http_requests_total" in metrics.text

    with client.websocket_connect("/ws/telemetry") as ws:
        ws.send_json({"device_uid": uid, "moisture": 31.2})
        ack = ws.receive_json()
        assert ack["status"] == "acked"
