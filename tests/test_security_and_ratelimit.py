"""Security, Rate Limiter, Upload Sanitization & Cross-Tenant Isolation Tests."""

from __future__ import annotations

from uuid import uuid4

from fastapi.testclient import TestClient

from backend.app.core.rate_limit import InMemoryRateLimiter
from backend.app.core.security import generate_api_key, hash_password, sanitize_filename, verify_password


def test_security_utilities_and_rate_limiter() -> None:
    pw = "VeryLongPassword-" + "x" * 90
    hashed = hash_password(pw)
    assert verify_password(pw, hashed) is True
    assert verify_password("wrong", hashed) is False

    assert sanitize_filename("../../etc/passwd") == "passwd"
    assert sanitize_filename("leaf image (1).png") == "leaf_image__1_.png"
    assert generate_api_key().startswith("agri_")

    limiter = InMemoryRateLimiter(max_requests=2, window_seconds=60)
    assert limiter.allow("10.0.0.1")[0] is True
    assert limiter.allow("10.0.0.1")[0] is True
    allowed, retry = limiter.allow("10.0.0.1")
    assert allowed is False
    assert retry >= 1


def test_cross_tenant_isolation_across_domain_resources(client: TestClient) -> None:
    def _reg(role: str) -> dict:
        r = client.post(
            "/api/v1/auth/register",
            json={
                "email": f"iso_{uuid4().hex[:8]}@agricloud.io",
                "password": "Password123!",
                "full_name": "Iso User",
                "tenant_name": f"IsoOrg-{uuid4().hex[:5]}",
                "role_name": role,
            },
        )
        return {"Authorization": f"Bearer {r.json()['tokens']['access_token']}"}

    h_a = _reg("farmer")
    h_b = _reg("farmer")

    farm_a = client.post(
        "/api/v1/farms",
        headers=h_a,
        json={"name": "A Farm", "region": "West", "total_area_hectares": 10, "latitude": 20.0, "longitude": 75.0},
    ).json()
    field_a = client.post(
        "/api/v1/fields",
        headers=h_a,
        json={
            "farm_id": farm_a["id"],
            "name": "A Field",
            "boundary_geojson": {"type": "Polygon", "coordinates": [[[75.0, 20.0], [75.01, 20.0], [75.01, 20.01], [75.0, 20.01], [75.0, 20.0]]]},
        },
    ).json()

    # Tenant B cannot attach fields, soil samples, irrigation, or IoT devices to Tenant A's IDs
    assert client.post(
        "/api/v1/fields",
        headers=h_b,
        json={
            "farm_id": farm_a["id"],
            "name": "Hijack Field",
            "boundary_geojson": {"type": "Polygon", "coordinates": [[[75.0, 20.0], [75.01, 20.0], [75.01, 20.01], [75.0, 20.01], [75.0, 20.0]]]},
        },
    ).status_code == 404

    assert client.post(
        "/api/v1/soil/samples",
        headers=h_b,
        json={"field_id": field_a["id"], "nitrogen_n": 50, "phosphorus_p": 30, "potassium_k": 30, "ph": 6.5},
    ).status_code == 404

    assert client.post(
        "/api/v1/irrigation/schedule",
        headers=h_b,
        json={"field_id": field_a["id"], "crop_name": "wheat"},
    ).status_code == 404

    assert client.post(
        "/api/v1/iot/devices",
        headers=h_b,
        json={"field_id": field_a["id"], "device_uid": f"HIJ-{uuid4().hex[:5]}", "device_type": "probe"},
    ).status_code == 404

    farmer_a = client.post(
        "/api/v1/farmers",
        headers=h_a,
        json={"full_name": "Tenant A Farmer", "region": "West"},
    ).json()
    sup_a = client.post(
        "/api/v1/supply/suppliers",
        headers=h_a,
        json={"name": "Tenant A Supplier", "category": "seed", "region": "West", "contact_email": "a@sup.io"},
    ).json()

    # Tenant B cannot attach optional foreign keys pointing to Tenant A resources or unknown IDs
    assert client.post(
        "/api/v1/farms",
        headers=h_b,
        json={"name": "Hijack Farmer Farm", "farmer_id": farmer_a["id"], "region": "West", "total_area_hectares": 5, "latitude": 20.0, "longitude": 75.0},
    ).status_code == 404
    assert client.post(
        "/api/v1/weather/observations",
        headers=h_b,
        json={"farm_id": farm_a["id"], "region": "West", "temperature_c": 26.0, "humidity_pct": 60.0},
    ).status_code == 404
    assert client.post(
        "/api/v1/finance/transactions",
        headers=h_b,
        json={"farm_id": farm_a["id"], "tx_type": "expense", "category": "seed", "amount": 100.0},
    ).status_code == 404
    assert client.post(
        "/api/v1/supply/inventory",
        headers=h_b,
        json={"supplier_id": sup_a["id"], "sku": "HIJ-1", "name": "Seed", "category": "seed", "quantity": 10, "unit_price": 5.0},
    ).status_code == 404
    assert client.post(
        "/api/v1/supply/orders",
        headers=h_b,
        json={"supplier_id": sup_a["id"], "item_name": "Seed", "quantity": 2, "total_amount": 10.0},
    ).status_code == 404
    assert client.post(
        "/api/v1/equipment",
        headers=h_b,
        json={"farm_id": farm_a["id"], "name": "Hijack Tractor", "equipment_type": "tractor"},
    ).status_code == 404


def test_invalid_disease_upload_rejected(client: TestClient) -> None:
    r = client.post(
        "/api/v1/auth/register",
        json={
            "email": f"img_{uuid4().hex[:8]}@agricloud.io",
            "password": "Password123!",
            "full_name": "Img Tester",
            "tenant_name": "ImgOrg",
            "role_name": "farmer",
        },
    )
    h = {"Authorization": f"Bearer {r.json()['tokens']['access_token']}"}
    farm = client.post(
        "/api/v1/farms",
        headers=h,
        json={"name": "Img Farm", "region": "South", "total_area_hectares": 5, "latitude": 12.0, "longitude": 77.0},
    ).json()
    field = client.post(
        "/api/v1/fields",
        headers=h,
        json={
            "farm_id": farm["id"],
            "name": "Img Field",
            "boundary_geojson": {"type": "Polygon", "coordinates": [[[77.0, 12.0], [77.01, 12.0], [77.01, 12.01], [77.0, 12.01], [77.0, 12.0]]]},
        },
    ).json()

    bad = client.post(
        "/api/v1/disease/detect",
        headers=h,
        data={"field_id": field["id"], "crop_name": "tomato"},
        files={"image": ("not_an_image.txt", b"hello world", "text/plain")},
    )
    assert bad.status_code == 422


def test_readiness_probe_exempt_from_rate_limit_middleware() -> None:
    from fastapi import FastAPI
    from fastapi.testclient import TestClient as LocalTestClient
    from backend.app.core.rate_limit import RateLimitMiddleware

    probe_app = FastAPI()
    probe_app.add_middleware(RateLimitMiddleware, max_requests=2, window_seconds=60)

    @probe_app.get("/health/ready")
    def _ready() -> dict:
        return {"ready": True}

    @probe_app.get("/api/v1/sample")
    def _sample() -> dict:
        return {"ok": True}

    with LocalTestClient(probe_app) as tc:
        assert tc.get("/api/v1/sample").status_code == 200
        assert tc.get("/api/v1/sample").status_code == 200
        limited = tc.get("/api/v1/sample")
        assert limited.status_code == 429
        limited_body = limited.json()
        assert limited_body["error_code"] == "rate_limit_exceeded"
        assert limited_body["retry_after_seconds"] >= 1
        assert "correlation_id" in limited_body and "timestamp" in limited_body
        assert limited.headers.get("X-Content-Type-Options") == "nosniff"

        # /health/ready remains exempt even after normal API routes hit 429
        for _ in range(5):
            ready = tc.get("/health/ready")
            assert ready.status_code == 200
            assert ready.json()["ready"] is True
