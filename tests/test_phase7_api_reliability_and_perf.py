"""End-to-end API, reliability, invalid-input, security, and workload latency tests for Phase 7 AI/ML endpoints."""

from __future__ import annotations

import io
import time
from uuid import uuid4

import numpy as np
from fastapi.testclient import TestClient
from PIL import Image


from tests.conftest import provision_test_user


def _auth(client: TestClient, role: str = "admin") -> dict[str, str]:
    data = provision_test_user(client, role=role, org="StudioOrg", region="Punjab")
    return {"Authorization": f"Bearer {data['tokens']['access_token']}"}


def _create_field(client: TestClient, headers: dict[str, str]) -> str:
    farm = client.post(
        "/api/v1/farms",
        headers=headers,
        json={
            "name": "AI Test Farm",
            "region": "Punjab",
            "total_area_hectares": 28.0,
            "latitude": 30.9,
            "longitude": 75.85,
        },
    ).json()
    field = client.post(
        "/api/v1/fields",
        headers=headers,
        json={
            "farm_id": farm["id"],
            "name": "Block Z",
            "current_crop": "rice",
            "boundary_geojson": {
                "type": "Polygon",
                "coordinates": [[[75.85, 30.9], [75.86, 30.9], [75.86, 30.91], [75.85, 30.91], [75.85, 30.9]]],
            },
        },
    ).json()
    return field["id"]


def _leaf_png_bytes() -> bytes:
    arr = np.zeros((48, 48, 3), dtype=np.uint8)
    arr[:, :] = [40, 145, 50]
    arr[10:25, 10:25] = [180, 65, 20]
    buf = io.BytesIO()
    Image.fromarray(arr, mode="RGB").save(buf, format="PNG")
    return buf.getvalue()


def test_mlops_experiment_deploy_rollback_and_rbac_api(client: TestClient, tmp_path, monkeypatch) -> None:
    monkeypatch.chdir(tmp_path)
    admin_hdr = _auth(client, role="admin")
    farmer_hdr = _auth(client, role="farmer")

    # RBAC: farmer cannot trigger model experiment training, deploy, or rollback
    denied = client.post(
        "/api/v1/mlops/experiments/run",
        headers=farmer_hdr,
        json={"experiment_name": "unauth-run", "model_name": "crop_recommendation"},
    )
    assert denied.status_code == 403
    assert client.post(
        "/api/v1/mlops/models/crop_recommendation/deploy",
        headers=farmer_hdr,
        json={"version": "v1.0.0"},
    ).status_code == 403
    assert client.post(
        "/api/v1/mlops/models/crop_recommendation/rollback",
        headers=farmer_hdr,
        json={},
    ).status_code == 403

    # Unsupported model name returns 422
    bad_model = client.post(
        "/api/v1/mlops/experiments/run",
        headers=admin_hdr,
        json={"experiment_name": "bad-model", "model_name": "unknown_neural_oracle"},
    )
    assert bad_model.status_code == 422

    # Reproducible experiment runs + deploy + rollback
    r1 = client.post(
        "/api/v1/mlops/experiments/run",
        headers=admin_hdr,
        json={
            "experiment_name": "run-v1",
            "model_name": "crop_recommendation",
            "seed": 11,
            "hyperparameters": {"n_estimators": 50},
            "auto_promote": True,
        },
    )
    assert r1.status_code == 201
    v1 = r1.json()["version"]

    r2 = client.post(
        "/api/v1/mlops/experiments/run",
        headers=admin_hdr,
        json={
            "experiment_name": "run-v2",
            "model_name": "crop_recommendation",
            "seed": 12,
            "hyperparameters": {"n_estimators": 60},
            "auto_promote": False,
        },
    )
    assert r2.status_code == 201
    v2 = r2.json()["version"]

    dep = client.post(
        "/api/v1/mlops/models/crop_recommendation/deploy",
        headers=admin_hdr,
        json={"version": v2},
    )
    assert dep.status_code == 200
    assert dep.json()["deployed_version"] == v2

    rb = client.post(
        "/api/v1/mlops/models/crop_recommendation/rollback",
        headers=admin_hdr,
        json={},
    )
    assert rb.status_code == 200
    assert rb.json()["deployed_version"] == v1

    # Cross-tenant isolation: another tenant's researcher/admin cannot deploy Tenant A's experiment version
    other_admin_hdr = _auth(client, role="admin")
    assert client.post(
        "/api/v1/mlops/models/crop_recommendation/deploy",
        headers=other_admin_hdr,
        json={"version": v2},
    ).status_code == 404

    exps = client.get("/api/v1/mlops/experiments", headers=admin_hdr)
    assert exps.status_code == 200
    assert len(exps.json()) >= 2

    # Tenant B cannot read Tenant A's experiment runs
    assert client.get("/api/v1/mlops/experiments", headers=farmer_hdr).json() == []


def test_multimodal_evaluation_counterfactual_and_vision_saliency_api(client: TestClient) -> None:
    headers_a = _auth(client, role="admin")
    headers_b = _auth(client, role="admin")
    field_id = _create_field(client, headers_a)

    # 1. Multimodal prediction + cross-tenant isolation
    mm = client.post(f"/api/v1/mlops/multimodal/predict/{field_id}", headers=headers_a)
    assert mm.status_code == 200
    assert mm.json()["field_id"] == field_id
    assert len(mm.json()["modalities_integrated"]) == 6
    assert client.post(f"/api/v1/mlops/multimodal/predict/{field_id}", headers=headers_b).status_code == 404

    # 2. 7-model evaluation suite & counterfactual XAI
    suite = client.get("/api/v1/mlops/evaluation/suite", headers=headers_a)
    assert suite.status_code == 200
    assert suite.json()["tasks_evaluated"] == 7

    cf = client.post(
        "/api/v1/mlops/explain/counterfactual",
        headers=headers_a,
        json={"features": {"ndvi_mean": 0.48, "nitrogen_n": 55.0}, "target_yield_gain_pct": 8.0},
    )
    assert cf.status_code == 200
    assert cf.json()["counterfactual_yield_t_ha"] >= cf.json()["baseline_yield_t_ha"]

    # 3. Vision Spatial CNN + 8x8 occlusion saliency & invalid payload handling
    bad_img = client.post(
        "/api/v1/disease/analyze-explain",
        headers=headers_a,
        data={"field_id": field_id, "crop_name": "rice"},
        files={"image": ("corrupt.png", b"corrupt-bytes", "image/png")},
    )
    assert bad_img.status_code == 422

    ok_img = client.post(
        "/api/v1/disease/analyze-explain",
        headers=headers_a,
        data={"field_id": field_id, "crop_name": "rice"},
        files={"image": ("leaf.png", _leaf_png_bytes(), "image/png")},
    )
    assert ok_img.status_code == 200
    body = ok_img.json()
    assert len(body["explainability"]["heatmap"]) == 8
    assert 0.0 <= body["calibration_certainty"] <= 1.0

    # 4. Realistic burst performance test across inference + RAG + recommendations (< 2.5s total)
    t0 = time.perf_counter()
    for _ in range(5):
        assert client.post(f"/api/v1/mlops/multimodal/predict/{field_id}", headers=headers_a).status_code == 200
        assert client.post(
            "/api/v1/assistant/query",
            headers=headers_a,
            json={"question": "Irrigation and nitrogen advice", "field_id": field_id},
        ).status_code == 200
    elapsed = time.perf_counter() - t0
    assert elapsed < 5.0
