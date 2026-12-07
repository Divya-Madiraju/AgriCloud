"""Phase 5B Tests: Multi-Tenant Organization, Subscriptions, Permissions Matrix & Notifications."""

from __future__ import annotations

from uuid import uuid4

from fastapi.testclient import TestClient


def test_enterprise_organization_subscription_permissions_and_notifications(client: TestClient) -> None:
    reg = client.post(
        "/api/v1/auth/register",
        json={
            "email": f"org5_{uuid4().hex[:8]}@agricloud.io",
            "password": "StrongPassword123!",
            "full_name": "Org Admin",
            "tenant_name": "AgriCorp Global",
            "role_name": "admin",
            "region": "South Asia",
        },
    )
    assert reg.status_code == 201
    headers = {"Authorization": f"Bearer {reg.json()['tokens']['access_token']}"}

    # Get & Update Organization + Plan Tier
    org = client.get("/api/v1/admin/organization", headers=headers)
    assert org.status_code == 200
    assert org.json()["name"] == "AgriCorp Global"

    upd = client.patch(
        "/api/v1/admin/organization",
        headers=headers,
        json={"name": "AgriCorp Enterprise Holdings", "region": "Global", "plan_tier": "professional"},
    )
    assert upd.status_code == 200
    assert upd.json()["plan_tier"] == "professional"

    # Subscription usage reflects professional plan quotas (max_users=40, max_farms=80)
    usage = client.get("/api/v1/admin/subscription-usage", headers=headers)
    assert usage.status_code == 200
    assert usage.json()["plan_tier"] == "professional"
    assert usage.json()["quotas"]["users"]["limit"] == 40
    assert usage.json()["quotas"]["users"]["used"] == 1

    # Permissions matrix
    matrix = client.get("/api/v1/admin/permissions-matrix", headers=headers)
    assert matrix.status_code == 200
    roles = {row["role"]: row["permissions"] for row in matrix.json()}
    assert "admin:manage" in roles["admin"]
    assert "farms:write" in roles["farmer"]

    # Trigger notification via extreme weather, mark individual & all read
    client.post(
        "/api/v1/weather/observations",
        headers=headers,
        json={"region": "Global", "temperature_c": 43.0, "humidity_pct": 18.0, "rainfall_mm": 0.0},
    )
    notifs = client.get("/api/v1/notifications", headers=headers).json()
    assert len(notifs) >= 1
    nid = notifs[0]["id"]
    mk1 = client.patch(f"/api/v1/notifications/{nid}/read", headers=headers)
    assert mk1.status_code == 200
    assert mk1.json()["is_read"] is True

    mk_all = client.post("/api/v1/notifications/mark-all-read", headers=headers)
    assert mk_all.status_code == 200

    # Executive admin report
    exec_rep = client.get("/api/v1/admin/executive-report", headers=headers)
    assert exec_rep.status_code == 200
    assert exec_rep.json()["organization"]["name"] == "AgriCorp Enterprise Holdings"
    assert len(exec_rep.json()["recent_audit_actions"]) >= 1

    # Non-admin blocked from org update & permissions matrix
    farmer_reg = client.post(
        "/api/v1/auth/register",
        json={
            "email": f"frm5_{uuid4().hex[:8]}@agricloud.io",
            "password": "StrongPassword123!",
            "full_name": "Regular Farmer",
            "tenant_name": "SmallFarm",
            "role_name": "farmer",
        },
    )
    fh = {"Authorization": f"Bearer {farmer_reg.json()['tokens']['access_token']}"}
    assert client.get("/api/v1/admin/organization", headers=fh).status_code == 403
    assert client.get("/api/v1/admin/permissions-matrix", headers=fh).status_code == 403
