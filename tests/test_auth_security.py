"""Security, Authentication, Refresh Token Rotation, RBAC & Multi-Tenant Isolation Tests."""

from __future__ import annotations

from uuid import uuid4

from fastapi.testclient import TestClient

from tests.conftest import provision_test_user


def _register_user(client: TestClient, role: str = "farmer", org: str = "OrgA") -> dict:
    return provision_test_user(client, role=role, org=org, region="South Asia")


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


def test_public_registration_rejects_privileged_roles_and_protects_mlops(client: TestClient) -> None:
    for blocked_role in ("admin", "researcher", "gov_official"):
        res = client.post(
            "/api/v1/auth/register",
            json={
                "email": f"blocked_{blocked_role}_{uuid4().hex[:6]}@agricloud.io",
                "password": "StrongPassword123!",
                "full_name": f"Blocked {blocked_role}",
                "tenant_name": "AttackerOrg",
                "role_name": blocked_role,
            },
        )
        assert res.status_code == 403, f"Expected 403 for {blocked_role}, got {res.status_code}: {res.text}"

    # Legitimate farmer public registration continues to succeed
    farmer_res = client.post(
        "/api/v1/auth/register",
        json={
            "email": f"ok_farmer_{uuid4().hex[:6]}@agricloud.io",
            "password": "StrongPassword123!",
            "full_name": "Valid Farmer",
            "tenant_name": "ValidFarmOrg",
            "role_name": "farmer",
        },
    )
    assert farmer_res.status_code == 201
    farmer_headers = {"Authorization": f"Bearer {farmer_res.json()['tokens']['access_token']}"}
    farmer_id = farmer_res.json()["user"]["id"]

    # Unauthorized farmer cannot self-promote or deploy/rollback shared ML models
    assert (
        client.patch(
            f"/api/v1/auth/users/{farmer_id}/role",
            headers=farmer_headers,
            json={"role_name": "admin"},
        ).status_code
        == 403
    )
    assert (
        client.post(
            "/api/v1/mlops/models/crop_recommendation/deploy",
            headers=farmer_headers,
            json={"version": "v1.0.0"},
        ).status_code
        == 403
    )
    assert (
        client.post(
            "/api/v1/mlops/models/crop_recommendation/rollback",
            headers=farmer_headers,
            json={},
        ).status_code
        == 403
    )

    # Admin within same tenant can legitimately assign roles via IAM endpoint
    admin_data = provision_test_user(client, role="admin", org="AdminPromoteOrg")
    admin_headers = {"Authorization": f"Bearer {admin_data['tokens']['access_token']}"}
    admin_id = admin_data["user"]["id"]
    promote = client.patch(
        f"/api/v1/auth/users/{admin_id}/role",
        headers=admin_headers,
        json={"role_name": "researcher"},
    )
    assert promote.status_code == 200
    assert promote.json()["role_name"] == "researcher"
