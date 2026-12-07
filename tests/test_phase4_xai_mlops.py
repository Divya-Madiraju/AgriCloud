"""Phase 4A Tests: Explainable AI (XAI), Multi-Algorithm Benchmarking & Retraining Workflow."""

from __future__ import annotations

from uuid import uuid4

import pytest
from fastapi.testclient import TestClient

from ml.mlops.benchmarking import benchmark_task_models
from ml.mlops.explainability import explain_prediction


def test_xai_local_attributions_and_counterfactuals() -> None:
    crop_xai = explain_prediction(
        "crop_recommendation",
        {"N": 85, "P": 48, "K": 42, "temperature_c": 24.5, "humidity_pct": 82, "ph": 6.4, "rainfall_mm": 225},
    )
    assert crop_xai["predicted_label"] == "rice"
    assert len(crop_xai["top_drivers"]) == 4
    assert set(crop_xai["feature_contributions"].keys()) == {"N", "P", "K", "temperature_c", "humidity_pct", "ph", "rainfall_mm"}

    yield_xai = explain_prediction(
        "crop_yield_forecasting",
        {"ndvi_mean": 0.72, "rainfall_mm": 800, "avg_temp_c": 23, "nitrogen_n": 95, "ph": 6.5, "gdd_accumulated": 1600},
    )
    assert yield_xai["counterfactual_plus_10pct_ndvi_20n"] > 0

    soil_xai = explain_prediction(
        "soil_suitability_prediction",
        {"nitrogen_n": 100, "phosphorus_p": 60, "potassium_k": 70, "ph": 6.5, "organic_carbon_pct": 1.0, "electrical_conductivity": 0.4, "moisture_pct": 30},
    )
    assert soil_xai["unit"] == "score_0_100"

    with pytest.raises(ValueError):
        explain_prediction("unknown_model", {})


def test_multi_algorithm_benchmark_and_retrain_api(client: TestClient) -> None:
    bench_crop = benchmark_task_models("crop_recommendation")
    assert bench_crop["champion"] in {"RandomForestClassifier", "ExtraTreesClassifier", "GradientBoostingClassifier", "LogisticRegression"}
    assert len(bench_crop["leaderboard"]) == 4
    assert bench_crop["leaderboard"][0]["mean_score"] >= 0.85

    reg = client.post(
        "/api/v1/auth/register",
        json={
            "email": f"xai_{uuid4().hex[:8]}@agricloud.io",
            "password": "StrongPassword123!",
            "full_name": "MLOps Lead",
            "tenant_name": f"MLOrg-{uuid4().hex[:4]}",
            "role_name": "researcher",
        },
    )
    headers = {"Authorization": f"Bearer {reg.json()['tokens']['access_token']}"}

    ex = client.post(
        "/api/v1/mlops/explain",
        headers=headers,
        json={"model_name": "crop_recommendation", "features": {"N": 85, "P": 48, "K": 42, "rainfall_mm": 220}},
    )
    assert ex.status_code == 200
    assert ex.json()["predicted_label"]

    b_res = client.post("/api/v1/mlops/benchmark", headers=headers, json={"task": "crop_yield_forecasting"})
    assert b_res.status_code == 200
    assert len(b_res.json()["leaderboard"]) == 3

    # No drift -> no retrain
    no_ret = client.post(
        "/api/v1/mlops/retrain",
        headers=headers,
        json={"model_name": "crop_recommendation", "reference_values": [10, 11, 12, 13, 14, 15], "current_values": [10, 11, 12, 13, 14, 15]},
    )
    assert no_ret.status_code == 200
    assert no_ret.json()["retrained"] is False

    # Drifted -> retrain + holdout promotion + DB version persisted
    ret = client.post(
        "/api/v1/mlops/retrain",
        headers=headers,
        json={"model_name": "crop_recommendation", "reference_values": [1, 2, 3, 4, 5, 6], "current_values": [30, 31, 32, 33, 34, 35]},
    )
    assert ret.status_code == 200
    assert ret.json()["retrained"] is True
    assert ret.json()["promoted"] is True

    vers = client.get("/api/v1/mlops/versions?model_name=crop_recommendation", headers=headers)
    assert vers.status_code == 200
    assert len(vers.json()) >= 1
