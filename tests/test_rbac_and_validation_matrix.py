"""Parameterized RBAC Permission Matrix, Schema Boundary Validation & Pagination Tests."""

from __future__ import annotations

from typing import Generator
from uuid import uuid4

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session, sessionmaker

from backend.app.db.session import get_db
from backend.app.main import app


@pytest.fixture(scope="module")
def module_client(test_db_engine) -> Generator[TestClient, None, None]:
    TestingSession = sessionmaker(autocommit=False, autoflush=False, bind=test_db_engine)

    def override_get_db() -> Generator[Session, None, None]:
        db = TestingSession()
        try:
            yield db
        finally:
            db.close()

    app.dependency_overrides[get_db] = override_get_db
    with TestClient(app) as tc:
        yield tc
    app.dependency_overrides.clear()


from tests.conftest import provision_test_user


@pytest.fixture(scope="module")
def role_tokens(module_client: TestClient) -> dict[str, dict[str, str]]:
    tokens: dict[str, dict[str, str]] = {}
    for role in ["admin", "farmer", "agronomist", "researcher", "supplier", "business", "gov_official", "analyst"]:
        data = provision_test_user(module_client, role=role, org=f"MatrixOrg-{role}")
        tokens[role] = {"Authorization": f"Bearer {data['tokens']['access_token']}"}
    return tokens


@pytest.mark.parametrize(
    "role,expected_admin_status,expected_research_status,expected_audit_status",
    [
        ("admin", 200, 201, 200),
        ("farmer", 403, 403, 403),
        ("agronomist", 403, 201, 200),
        ("researcher", 403, 201, 403),
        ("supplier", 403, 403, 403),
        ("business", 403, 403, 403),
        ("gov_official", 403, 403, 403),
        ("analyst", 403, 403, 200),
    ],
)
def test_rbac_permission_matrix(
    module_client: TestClient,
    role_tokens: dict[str, dict[str, str]],
    role: str,
    expected_admin_status: int,
    expected_research_status: int,
    expected_audit_status: int,
) -> None:
    headers = role_tokens[role]
    assert module_client.get("/api/v1/admin/overview", headers=headers).status_code == expected_admin_status
    assert module_client.get("/api/v1/auth/audit-logs", headers=headers).status_code == expected_audit_status
    res_exp = module_client.post(
        "/api/v1/research/experiments",
        headers=headers,
        json={"title": f"Trial {role}", "hypothesis": "Test", "crop_name": "wheat"},
    )
    assert res_exp.status_code == expected_research_status


@pytest.mark.parametrize(
    "farm_payload",
    [
        {"name": "X", "region": "East", "total_area_hectares": 10, "latitude": 20, "longitude": 75},
        {"name": "Zero Area", "region": "East", "total_area_hectares": 0, "latitude": 20, "longitude": 75},
        {"name": "Bad Lat", "region": "East", "total_area_hectares": 10, "latitude": 95, "longitude": 75},
        {"name": "Bad Lon", "region": "East", "total_area_hectares": 10, "latitude": 20, "longitude": -185},
    ],
)
def test_farm_schema_validation_rejects_invalid_bounds(
    module_client: TestClient,
    role_tokens: dict[str, dict[str, str]],
    farm_payload: dict,
) -> None:
    res = module_client.post("/api/v1/farms", headers=role_tokens["farmer"], json=farm_payload)
    assert res.status_code == 422


@pytest.mark.parametrize(
    "bad_geojson",
    [
        {"type": "Point", "coordinates": [75.0, 20.0]},
        {"type": "Polygon", "coordinates": []},
        {"type": "Polygon", "coordinates": [[[75.0, 20.0], [75.1, 20.0], [75.0, 20.0]]]},
        {"type": "Polygon", "coordinates": [[[200.0, 20.0], [75.1, 20.0], [75.1, 20.1], [200.0, 20.0]]]},
    ],
)
def test_field_geojson_validation_rejects_malformed_polygons(
    module_client: TestClient,
    role_tokens: dict[str, dict[str, str]],
    bad_geojson: dict,
) -> None:
    headers = role_tokens["farmer"]
    farm = module_client.post(
        "/api/v1/farms",
        headers=headers,
        json={"name": "GeoValFarm", "region": "North", "total_area_hectares": 15, "latitude": 30, "longitude": 75},
    ).json()
    res = module_client.post(
        "/api/v1/fields",
        headers=headers,
        json={"farm_id": farm["id"], "name": "Bad Poly", "boundary_geojson": bad_geojson},
    )
    assert res.status_code == 422


@pytest.mark.parametrize(
    "soil_override",
    [
        {"nitrogen_n": -5.0},
        {"nitrogen_n": 600.0},
        {"ph": 1.5},
        {"ph": 12.0},
        {"moisture_pct": 120.0},
    ],
)
def test_soil_sample_validation_bounds(
    module_client: TestClient,
    role_tokens: dict[str, dict[str, str]],
    soil_override: dict,
) -> None:
    headers = role_tokens["farmer"]
    farm = module_client.post(
        "/api/v1/farms",
        headers=headers,
        json={"name": "SoilValFarm", "region": "North", "total_area_hectares": 15, "latitude": 30, "longitude": 75},
    ).json()
    field = module_client.post(
        "/api/v1/fields",
        headers=headers,
        json={
            "farm_id": farm["id"],
            "name": "Soil Plot",
            "boundary_geojson": {"type": "Polygon", "coordinates": [[[75.0, 30.0], [75.01, 30.0], [75.01, 30.01], [75.0, 30.01], [75.0, 30.0]]]},
        },
    ).json()
    base = {"field_id": field["id"], "nitrogen_n": 70, "phosphorus_p": 40, "potassium_k": 40, "ph": 6.5}
    base.update(soil_override)
    assert module_client.post("/api/v1/soil/samples", headers=headers, json=base).status_code == 422


def test_pagination_across_farms(
    module_client: TestClient,
    role_tokens: dict[str, dict[str, str]],
) -> None:
    headers = role_tokens["business"]
    for idx in range(5):
        module_client.post(
            "/api/v1/farms",
            headers=headers,
            json={"name": f"PagFarm {idx}", "region": "West", "total_area_hectares": 10 + idx, "latitude": 21.0, "longitude": 74.0},
        )
    p1 = module_client.get("/api/v1/farms?page=1&page_size=2", headers=headers)
    p2 = module_client.get("/api/v1/farms?page=2&page_size=2", headers=headers)
    assert p1.status_code == 200
    assert len(p1.json()["items"]) == 2
    assert len(p2.json()["items"]) == 2
    assert p1.json()["items"][0]["id"] != p2.json()["items"][0]["id"]


def test_list_endpoints_bounded_limit_offset_and_validation(
    module_client: TestClient,
    role_tokens: dict[str, dict[str, str]],
) -> None:
    headers = role_tokens["supplier"]
    for idx in range(4):
        res = module_client.post(
            "/api/v1/supply/suppliers",
            headers=headers,
            json={
                "name": f"Bound Supplier {idx}",
                "category": "seeds",
                "region": "Punjab",
                "contact_email": f"sup{idx}@agri.io",
            },
        )
        assert res.status_code == 201

    page_a = module_client.get("/api/v1/supply/suppliers?limit=2&offset=0", headers=headers)
    page_b = module_client.get("/api/v1/supply/suppliers?limit=2&offset=2", headers=headers)
    assert page_a.status_code == 200 and len(page_a.json()) == 2
    assert page_b.status_code == 200 and len(page_b.json()) == 2
    assert {r["id"] for r in page_a.json()}.isdisjoint({r["id"] for r in page_b.json()})

    assert module_client.get("/api/v1/supply/suppliers?limit=0", headers=headers).status_code == 422
    assert module_client.get("/api/v1/supply/suppliers?limit=501", headers=headers).status_code == 422
    assert module_client.get("/api/v1/iot/devices?offset=-1", headers=headers).status_code == 422
