"""API integration & multi-tenant security tests for Phase 6 /api/v1/data-platform/* endpoints."""

from __future__ import annotations

from uuid import uuid4

import pytest
from fastapi.testclient import TestClient


def _auth_headers(client: TestClient, role: str = "admin") -> dict[str, str]:
    email = f"dp_{uuid4().hex[:8]}@agricloud.io"
    reg = client.post(
        "/api/v1/auth/register",
        json={
            "email": email,
            "password": "StrongPassword123!",
            "full_name": f"Data Eng {role}",
            "tenant_name": f"DataOrg-{uuid4().hex[:6]}",
            "role_name": role,
            "region": "Punjab",
        },
    )
    assert reg.status_code == 201
    token = reg.json()["tokens"]["access_token"]
    return {"Authorization": f"Bearer {token}"}


def _create_farm_field(client: TestClient, headers: dict[str, str]) -> tuple[str, str]:
    farm_res = client.post(
        "/api/v1/farms",
        headers=headers,
        json={
            "name": "Lakehouse Estate",
            "region": "Punjab",
            "total_area_hectares": 40.0,
            "latitude": 30.92,
            "longitude": 75.86,
        },
    )
    assert farm_res.status_code == 201
    farm_id = farm_res.json()["id"]

    field_res = client.post(
        "/api/v1/fields",
        headers=headers,
        json={
            "farm_id": farm_id,
            "name": "Plot Alpha",
            "current_crop": "wheat",
            "boundary_geojson": {
                "type": "Polygon",
                "coordinates": [[[75.86, 30.92], [75.87, 30.92], [75.87, 30.93], [75.86, 30.93], [75.86, 30.92]]],
            },
        },
    )
    assert field_res.status_code == 201
    return farm_id, field_res.json()["id"]


def test_data_platform_lakehouse_warehouse_feature_store_e2e(client: TestClient, tmp_path, monkeypatch) -> None:
    monkeypatch.chdir(tmp_path)
    headers = _auth_headers(client)
    _farm_id, field_id = _create_farm_field(client, headers)

    # 1. Ingest Bronze partition
    ingest = client.post(
        "/api/v1/data-platform/lake/ingest-bronze",
        headers=headers,
        json={
            "domain": "soil_telemetry",
            "records": [
                {"field_id": field_id, "ph": 6.7, "moisture": 31.2},
                {"field_id": field_id, "ph": 6.7, "moisture": 31.2},
                {"field_id": field_id, "ph": 6.9, "moisture": 29.5},
            ],
        },
    )
    assert ingest.status_code == 201
    bronze = ingest.json()
    assert bronze["zone"] == "bronze"
    assert bronze["row_count"] == 3

    # 2. Promote Bronze -> Silver
    promote = client.post(
        f"/api/v1/data-platform/lake/promote/{bronze['id']}",
        headers=headers,
        json={
            "required_fields": ["field_id", "ph"],
            "quality_rules": [
                {"type": "not_null", "column": "field_id"},
                {"type": "range", "column": "ph", "min": 3.5, "max": 9.5},
            ],
        },
    )
    assert promote.status_code == 200
    prom_body = promote.json()
    assert prom_body["promoted"] is True
    assert prom_body["row_count"] == 2
    assert prom_body["duplicates_removed"] == 1

    # Promoting a Silver partition returns 422
    promote_silver = client.post(
        f"/api/v1/data-platform/lake/promote/{prom_body['silver_partition_id']}",
        headers=headers,
        json={"required_fields": ["field_id"], "quality_rules": []},
    )
    assert promote_silver.status_code == 422

    # 3. Verify lake partitions & lineage graph
    parts = client.get("/api/v1/data-platform/lake/partitions", headers=headers)
    assert parts.status_code == 200
    assert parts.json()["total"] == 2

    lineage = client.get("/api/v1/data-platform/lineage", headers=headers)
    assert lineage.status_code == 200
    assert len(lineage.json()["edges"]) >= 1

    # 4. Run Warehouse ELT + OLAP Rollup
    elt = client.post("/api/v1/data-platform/warehouse/run-elt", headers=headers)
    assert elt.status_code == 200
    assert elt.json()["facts_loaded"] >= 1

    olap = client.get("/api/v1/data-platform/warehouse/olap", headers=headers)
    assert olap.status_code == 200
    assert olap.json()["total_fact_rows"] >= 1
    assert olap.json()["by_region"][0]["region"] == "Punjab"

    # 5. Materialize & query Feature Store
    mat1 = client.post(f"/api/v1/data-platform/feature-store/materialize/{field_id}", headers=headers)
    assert mat1.status_code == 201
    assert mat1.json()["version"] == 1

    mat2 = client.post(f"/api/v1/data-platform/feature-store/materialize/{field_id}", headers=headers)
    assert mat2.status_code == 201
    assert mat2.json()["version"] == 2

    online = client.get(f"/api/v1/data-platform/feature-store/{field_id}", headers=headers)
    assert online.status_code == 200
    assert online.json()["version"] == 2


@pytest.mark.parametrize(
    ("rows", "expected_passed"),
    [
        ([{"field_id": "f1", "ph": 6.5}, {"field_id": "f2", "ph": 7.2}], True),
        ([{"field_id": "f1", "ph": 14.0}], False),
        ([{"field_id": None, "ph": 6.5}], False),
    ],
)
def test_quality_check_matrix(client: TestClient, rows, expected_passed: bool) -> None:
    headers = _auth_headers(client)
    res = client.post(
        "/api/v1/data-platform/quality/check",
        headers=headers,
        json={
            "dataset_name": "soil.batch",
            "domain": "soil",
            "rows": rows,
            "rules": [
                {"type": "not_null", "column": "field_id"},
                {"type": "range", "column": "ph", "min": 3.5, "max": 9.5},
            ],
        },
    )
    assert res.status_code == 201
    assert res.json()["passed"] is expected_passed

    reports = client.get("/api/v1/data-platform/quality/reports", headers=headers)
    assert reports.status_code == 200
    assert reports.json()["total"] == 1


def test_streams_dags_retry_and_distributed_processing(client: TestClient, tmp_path, monkeypatch) -> None:
    monkeypatch.chdir(tmp_path)
    headers = _auth_headers(client)

    # 1. Produce telemetry to partitioned Kafka WAL
    for i, val in enumerate([29.0, 31.5, 85.0]):
        prod = client.post(
            "/api/v1/data-platform/streams/produce",
            headers=headers,
            json={
                "topic": "iot.telemetry",
                "key": f"dev-{i}",
                "value": {
                    "device_id": f"dev-{i}",
                    "metric_name": "soil_moisture",
                    "metric_value": val,
                    "is_anomaly": val > 70.0,
                },
            },
        )
        assert prod.status_code == 201

    metrics_before = client.get("/api/v1/data-platform/streams/metrics", headers=headers)
    assert metrics_before.status_code == 200
    assert metrics_before.json()["total_lag"] == 3
    assert metrics_before.json()["total_messages"] == 3

    # 2. Trigger Airflow DAGs + verify retry recovery
    sat_run = client.post(
        "/api/v1/data-platform/pipelines/run/agricloud_satellite_etl",
        headers=headers,
        json={"trigger_type": "manual", "context": {}},
    )
    assert sat_run.status_code == 201
    assert sat_run.json()["status"] == "succeeded"

    iot_run = client.post(
        "/api/v1/data-platform/pipelines/run/agricloud_iot_stream_warehouse",
        headers=headers,
        json={"trigger_type": "scheduled", "context": {}},
    )
    assert iot_run.status_code == 201
    assert iot_run.json()["status"] == "succeeded"

    retried = client.post(
        f"/api/v1/data-platform/pipelines/runs/{sat_run.json()['id']}/retry",
        headers=headers,
    )
    assert retried.status_code == 201
    assert retried.json()["trigger_type"] == "retry"
    assert retried.json()["retried_from_run_id"] == sat_run.json()["id"]

    runs_list = client.get("/api/v1/data-platform/pipelines/runs", headers=headers)
    assert runs_list.status_code == 200
    assert len(runs_list.json()["available_dags"]) == 2
    assert len(runs_list.json()["runs"]) == 3

    unknown_dag = client.post("/api/v1/data-platform/pipelines/run/missing_dag", headers=headers)
    assert unknown_dag.status_code == 404

    # 3. Direct stream consume & distributed sensor map-reduce
    cons = client.post(
        "/api/v1/data-platform/streams/consume",
        headers=headers,
        json={"topic": "iot.telemetry", "consumer_group": "test-group", "max_records": 50, "commit": True},
    )
    assert cons.status_code == 200
    assert cons.json()["consumed_count"] == 3
    assert cons.json()["window_aggregates"]["metrics"]["soil_moisture"]["anomaly_count"] == 1

    dist = client.post(
        "/api/v1/data-platform/processing/sensor-aggregate",
        headers=headers,
        json={
            "num_workers": 3,
            "records": [
                {"metric_name": "temp_c", "metric_value": 24.0, "is_anomaly": False},
                {"metric_name": "temp_c", "metric_value": 28.0, "is_anomaly": False},
                {"metric_name": "humidity_pct", "metric_value": 65.0, "is_anomaly": False},
            ],
        },
    )
    assert dist.status_code == 200
    assert dist.json()["record_count"] == 3
    assert dist.json()["result"]["metrics"]["temp_c"]["mean"] == 26.0


def test_data_platform_cross_tenant_isolation(client: TestClient, tmp_path, monkeypatch) -> None:
    monkeypatch.chdir(tmp_path)
    headers_a = _auth_headers(client)
    headers_b = _auth_headers(client)

    _farm_a, field_a = _create_farm_field(client, headers_a)
    part_a = client.post(
        "/api/v1/data-platform/lake/ingest-bronze",
        headers=headers_a,
        json={"domain": "iot", "records": [{"field_id": field_a, "ph": 6.5}]},
    ).json()
    run_a = client.post(
        "/api/v1/data-platform/pipelines/run/agricloud_satellite_etl",
        headers=headers_a,
        json={},
    ).json()

    # Tenant B must be completely isolated from Tenant A resources
    assert client.post(
        f"/api/v1/data-platform/lake/promote/{part_a['id']}",
        headers=headers_b,
        json={"required_fields": ["field_id"], "quality_rules": []},
    ).status_code == 404
    assert client.post(
        f"/api/v1/data-platform/feature-store/materialize/{field_a}",
        headers=headers_b,
    ).status_code == 404
    assert client.get(
        f"/api/v1/data-platform/feature-store/{field_a}",
        headers=headers_b,
    ).status_code == 404
    assert client.post(
        f"/api/v1/data-platform/pipelines/runs/{run_a['id']}/retry",
        headers=headers_b,
    ).status_code == 404
    assert client.get("/api/v1/data-platform/lake/partitions", headers=headers_b).json()["total"] == 0
    assert client.get("/api/v1/data-platform/pipelines/runs", headers=headers_b).json()["runs"] == []
