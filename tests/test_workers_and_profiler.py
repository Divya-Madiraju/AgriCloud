"""Tests for Background Workers, Data Profiler, Lineage DAG, and Report Exports."""

from __future__ import annotations

from uuid import uuid4

import pytest
from fastapi.testclient import TestClient

from backend.app.workers.task_runner import BackgroundTaskRegistry
from data_engineering.lineage import LineageCycleError, LineageGraph
from data_engineering.profiler import profile_dataset


def test_dataset_profiler_stats_and_types() -> None:
    rows = [
        {"nitrogen_n": 80, "ph": 6.4, "crop": "rice"},
        {"nitrogen_n": 100, "ph": 6.8, "crop": "wheat"},
        {"nitrogen_n": None, "ph": 6.6, "crop": ""},
    ]
    prof = profile_dataset(rows)
    assert prof["row_count"] == 3
    assert prof["column_count"] == 3
    assert prof["columns"]["nitrogen_n"]["inferred_type"] == "numeric"
    assert prof["columns"]["nitrogen_n"]["mean"] == 90.0
    assert prof["columns"]["crop"]["inferred_type"] == "categorical"
    assert profile_dataset([])["row_count"] == 0


def test_lineage_dag_and_cycle_rejection() -> None:
    dag = LineageGraph([("raw_soil", "clean_soil"), ("clean_soil", "crop_features")])
    assert dag.get_downstream("raw_soil") == ["clean_soil", "crop_features"]
    assert dag.get_upstream("crop_features") == ["clean_soil", "raw_soil"]

    with pytest.raises(LineageCycleError):
        dag.add_edge("crop_features", "raw_soil")
    with pytest.raises(LineageCycleError):
        dag.add_edge("raw_soil", "raw_soil")


def test_worker_retry_and_api_integration(client: TestClient) -> None:
    # Unit test retry behavior
    reg = BackgroundTaskRegistry()
    attempts = {"count": 0}

    def flaky(_payload: dict) -> dict:
        attempts["count"] += 1
        if attempts["count"] == 1:
            raise RuntimeError("transient glitch")
        return {"ok": True}

    reg.register("test.flaky", flaky)
    job = reg.dispatch("test.flaky", tenant_id="t1", payload={}, max_retries=2)
    assert job.status == "succeeded"
    assert job.retries == 1

    from tests.conftest import provision_test_user

    auth = provision_test_user(client, role="admin", org="WrkOrg")
    headers = {"Authorization": f"Bearer {auth['tokens']['access_token']}"}

    prof = client.post(
        "/api/v1/data-engineering/profile",
        headers=headers,
        json=[{"n": 80, "ph": 6.5}, {"n": 90, "ph": 6.7}],
    )
    assert prof.status_code == 200
    assert prof.json()["columns"]["n"]["mean"] == 85.0

    lin = client.post(
        "/api/v1/data-engineering/lineage",
        headers=headers,
        json={"source_dataset_id": "ds_raw", "target_dataset_id": "ds_curated", "transformation_name": "clean_npk"},
    )
    assert lin.status_code == 200
    assert "ds_curated" in lin.json()["downstream"]

    cyc = client.post(
        "/api/v1/data-engineering/lineage",
        headers=headers,
        json={"source_dataset_id": "ds_curated", "target_dataset_id": "ds_raw", "transformation_name": "cycle"},
    )
    assert cyc.status_code == 422

    job_res = client.post(
        "/api/v1/workers/jobs/dispatch",
        headers=headers,
        json={"task_name": "satellite.recompute_ndvi", "payload": {"red_band": 0.08, "nir_band": 0.52}},
    )
    assert job_res.status_code == 200
    assert job_res.json()["status"] == "succeeded"
    jid = job_res.json()["job_id"]
    assert client.get(f"/api/v1/workers/jobs/{jid}", headers=headers).json()["status"] == "succeeded"

    rep = client.post("/api/v1/reports/generate", headers=headers).json()
    md = client.get(f"/api/v1/reports/{rep['id']}/export?fmt=markdown", headers=headers)
    assert md.status_code == 200
    assert "# Executive Farm Intelligence Summary" in md.text
    csv_out = client.get(f"/api/v1/reports/{rep['id']}/export?fmt=csv", headers=headers)
    assert csv_out.status_code == 200
    assert "metric,value" in csv_out.text
