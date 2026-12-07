"""API & integration tests for Phase 7 6-Domain Recommendation Engine and Tenant-Isolated RAG Assistant."""

from __future__ import annotations

from uuid import uuid4

from fastapi.testclient import TestClient


def _auth(client: TestClient, role: str = "admin") -> dict[str, str]:
    email = f"p7_{uuid4().hex[:8]}@agricloud.io"
    reg = client.post(
        "/api/v1/auth/register",
        json={
            "email": email,
            "password": "StrongPassword123!",
            "full_name": f"Phase7 {role}",
            "tenant_name": f"AgriAI-{uuid4().hex[:6]}",
            "role_name": role,
            "region": "Punjab",
        },
    )
    assert reg.status_code == 201
    return {"Authorization": f"Bearer {reg.json()['tokens']['access_token']}"}


def _create_field_and_telemetry(client: TestClient, headers: dict[str, str]) -> str:
    farm = client.post(
        "/api/v1/farms",
        headers=headers,
        json={
            "name": "Precision Alpha",
            "region": "Punjab",
            "total_area_hectares": 35.0,
            "latitude": 30.92,
            "longitude": 75.86,
        },
    ).json()
    field = client.post(
        "/api/v1/fields",
        headers=headers,
        json={
            "farm_id": farm["id"],
            "name": "Block N1",
            "current_crop": "wheat",
            "boundary_geojson": {
                "type": "Polygon",
                "coordinates": [[[75.86, 30.92], [75.87, 30.92], [75.87, 30.93], [75.86, 30.93], [75.86, 30.92]]],
            },
        },
    ).json()

    client.post(
        "/api/v1/soil/samples",
        headers=headers,
        json={
            "field_id": field["id"],
            "nitrogen_n": 92.0,
            "phosphorus_p": 48.0,
            "potassium_k": 52.0,
            "ph": 6.6,
            "organic_carbon_pct": 0.9,
            "moisture_pct": 29.0,
        },
    )
    client.post(
        "/api/v1/market/prices",
        headers=headers,
        json={
            "commodity": "wheat",
            "market_hub": "Khanna Mandi",
            "region": "Punjab",
            "price_per_tonne": 310.0,
            "demand_index": 1.15,
        },
    )
    return field["id"]


def test_holistic_six_domain_recommendations_and_tenant_isolation(client: TestClient) -> None:
    headers_a = _auth(client, role="admin")
    headers_b = _auth(client, role="admin")
    field_id = _create_field_and_telemetry(client, headers_a)

    res = client.get(f"/api/v1/recommendations/holistic/{field_id}", headers=headers_a)
    assert res.status_code == 200
    body = res.json()
    assert body["field_id"] == field_id
    assert len(body["recommendations"]) == 6

    expected_domains = {
        "crop_selection",
        "irrigation_schedule",
        "fertilizer_application",
        "disease_prevention",
        "harvest_planning",
        "profitability_optimization",
    }
    actual_domains = {r["domain"] for r in body["recommendations"]}
    assert actual_domains == expected_domains

    for rec in body["recommendations"]:
        assert 0.0 < rec["confidence"] <= 1.0
        assert len(rec["assumptions"]) >= 1
        assert len(rec["limitations"]) >= 1
        assert isinstance(rec["supporting_data"], dict)

    # Tenant B must be blocked from Tenant A field recommendations
    blocked = client.get(f"/api/v1/recommendations/holistic/{field_id}", headers=headers_b)
    assert blocked.status_code == 404


def test_rag_tenant_doc_ingest_rbac_attribution_and_abstention(client: TestClient) -> None:
    farmer_hdr = _auth(client, role="farmer")
    agronomist_hdr = _auth(client, role="agronomist")
    other_tenant_hdr = _auth(client, role="admin")

    # RBAC: farmer cannot ingest verified KB docs
    forbidden = client.post(
        "/api/v1/assistant/ingest",
        headers=farmer_hdr,
        json={
            "slug": "farmer-unapproved",
            "title": "Unapproved note",
            "content": "Nitrogen basal dosing for wheat under drip.",
        },
    )
    assert forbidden.status_code == 403

    # Agronomist ingests verified tenant SOP
    ingest = client.post(
        "/api/v1/assistant/ingest",
        headers=agronomist_hdr,
        json={
            "slug": "khanna-rust-sop",
            "title": "Khanna Wheat Yellow Rust Prevention SOP",
            "category": "pathology_sop",
            "source_name": "Punjab Agronomy Institute Bulletin 2026",
            "content": "Scout wheat flag leaves at boot stage; apply propiconazole or tebuconazole only when yellow rust exceeds 5 percent leaf area.",
            "tags": ["wheat", "rust", "fungicide", "scouting"],
        },
    )
    assert ingest.status_code == 201

    # Matching query retrieves tenant SOP with source attribution
    q_res = client.post(
        "/api/v1/assistant/query",
        headers=agronomist_hdr,
        json={"question": "How should we manage yellow rust in wheat flag leaves?"},
    )
    assert q_res.status_code == 200
    ans = q_res.json()
    assert ans["abstained"] is False
    assert ans["confidence"] > 0.2
    assert any("khanna-rust-sop" in s for s in ans["sources"])

    # Tenant isolation: another tenant cannot see or retrieve agronomist's private doc
    other_docs = client.get("/api/v1/assistant/tenant-docs", headers=other_tenant_hdr)
    assert other_docs.status_code == 200
    assert len(other_docs.json()) == 0

    other_query = client.post(
        "/api/v1/assistant/query",
        headers=other_tenant_hdr,
        json={"question": "What does Khanna Wheat Yellow Rust Prevention SOP recommend?"},
    )
    assert other_query.status_code == 200
    assert not any("khanna-rust-sop" in s for s in other_query.json()["sources"])

    # Unsupported / out-of-domain query triggers safe abstention
    oob = client.post(
        "/api/v1/assistant/query",
        headers=agronomist_hdr,
        json={"question": "Predict bitcoin cryptocurrency options pricing tomorrow morning"},
    )
    assert oob.status_code == 200
    assert oob.json()["abstained"] is True
    assert oob.json()["confidence"] == 0.0
    assert oob.json()["sources"] == []
