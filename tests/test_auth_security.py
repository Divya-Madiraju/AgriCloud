"""Security, Authentication, Refresh Token Rotation, RBAC & Multi-Tenant Isolation Tests."""

from __future__ import annotations

from uuid import uuid4

from fastapi.testclient import TestClient


def _register_user(client: TestClient, role: str = "farmer", org: str = "OrgA") -> dict:
    email = f"user_{uuid4().hex[:8]}@agricloud.io"
    resp = client.post(
        "/api/v1/auth/register",
        json={
            "email": email,
            "password": "SecurePassword123!",
            "full_name": f"Test {role}",
            "tenant_name": f"{org}-{uuid4().hex[:4]}",
            "role_name": role,
            "region": "South Asia",
        },
    )
    assert resp.status_code == 201, resp.text
    return resp.json()


def test_health_and_security_headers(client: TestClient) -> None:
    res = client.get("/health")
    assert res.status_code == 200
    body = res.json()
    assert body["status"] == "ok"
    assert body["database"] == "healthy"
    assert res.headers.get("X-Content-Type-Options") == "nosniff"
    assert res.headers.get("X-Frame-Options") == "DENY"


def test_register_login_refresh_rotation_and_reuse_detection(client: TestClient) -> None:
    email = f"rot_{uuid4().hex[:8]}@agricloud.io"
    reg = client.post(
        "/api/v1/auth/register",
        json={
            "email": email,
            "password": "StrongPassword123!",
            "full_name": "Rotation User",
            "tenant_name": "RotationFarm",
            "role_name": "farmer",
        },
    )
    assert reg.status_code == 201
    refresh_1 = reg.json()["tokens"]["refresh_token"]

    # Login succeeds
    login = client.post("/api/v1/auth/login", json={"email": email, "password": "StrongPassword123!"})
    assert login.status_code == 200
    access = login.json()["tokens"]["access_token"]

    # /me succeeds
    me = client.get("/api/v1/auth/me", headers={"Authorization": f"Bearer {access}"})
    assert me.status_code == 200
    assert me.json()["email"] == email

    # Rotate refresh_1 -> refresh_2
    rot1 = client.post("/api/v1/auth/refresh", json={"refresh_token": refresh_1})
    assert rot1.status_code == 200
    refresh_2 = rot1.json()["refresh_token"]
    assert refresh_2 != refresh_1

    # Reusing revoked refresh_1 triggers family revocation
    reuse = client.post("/api/v1/auth/refresh", json={"refresh_token": refresh_1})
    assert reuse.status_code == 401

    # refresh_2 from the compromised family is now also revoked
    after_reuse = client.post("/api/v1/auth/refresh", json={"refresh_token": refresh_2})
    assert after_reuse.status_code == 401


def test_multitenant_isolation_and_rbac(client: TestClient) -> None:
    tenant_a = _register_user(client, role="farmer", org="TenantA")
    tenant_b = _register_user(client, role="farmer", org="TenantB")
    admin_a = _register_user(client, role="admin", org="AdminOrg")

    headers_a = {"Authorization": f"Bearer {tenant_a['tokens']['access_token']}"}
    headers_b = {"Authorization": f"Bearer {tenant_b['tokens']['access_token']}"}
    headers_admin = {"Authorization": f"Bearer {admin_a['tokens']['access_token']}"}

    # Tenant A creates a farm
    farm_res = client.post(
        "/api/v1/farms",
        headers=headers_a,
        json={
            "name": "Tenant A Private Farm",
            "region": "Punjab",
            "total_area_hectares": 12.0,
            "latitude": 30.9,
            "longitude": 75.8,
        },
    )
    assert farm_res.status_code == 201
    farm_id = farm_res.json()["id"]

    # Tenant B cannot read Tenant A's farm
    leak = client.get(f"/api/v1/farms/{farm_id}", headers=headers_b)
    assert leak.status_code == 404

    # Farmer cannot access Admin console
    forbidden = client.get("/api/v1/admin/overview", headers=headers_a)
    assert forbidden.status_code == 403

    # Admin can access Admin console
    ok = client.get("/api/v1/admin/overview", headers=headers_admin)
    assert ok.status_code == 200
    assert ok.json()["user_count"] >= 1
