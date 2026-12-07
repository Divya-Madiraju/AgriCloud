"""Phase 4E Tests: Multi-Crop, Multi-Disease, Soil, Weather, Market & Tenant Matrix."""

from __future__ import annotations

import io
from typing import Generator
from uuid import uuid4

import pytest
from fastapi.testclient import TestClient
from PIL import Image
from sqlalchemy.orm import Session, sessionmaker

from backend.app.db.session import get_db
from backend.app.main import app
from ml.datasets.agronomy_datasets import CROP_PROFILES
from ml.pipelines.crop_recommender import get_crop_recommender
from ml.pipelines.irrigation_fert import get_fertilizer_model, get_irrigation_model
from ml.pipelines.market_finance import get_market_model
from ml.pipelines.soil_models import get_soil_models
from ml.pipelines.vision_disease import get_disease_model
from ml.pipelines.yield_weather import get_weather_risk_model


@pytest.fixture(scope="module")
def p4_client(test_db_engine) -> Generator[TestClient, None, None]:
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


@pytest.mark.parametrize("crop_name", list(CROP_PROFILES.keys()))
def test_all_10_crops_recommended_from_profile_centroids(crop_name: str) -> None:
    prof = CROP_PROFILES[crop_name]
    model = get_crop_recommender()
    res = model.predict(
        nitrogen_n=prof["N"][0],
        phosphorus_p=prof["P"][0],
        potassium_k=prof["K"][0],
        temperature_c=prof["temp"][0],
        humidity_pct=prof["hum"][0],
        ph=prof["ph"][0],
        rainfall_mm=prof["rain"][0],
        top_k=3,
    )
    top3 = [c["crop"] for c in res["candidates"]]
    assert crop_name in top3
    assert res["confidence"] > 0.2


@pytest.mark.parametrize(
    "rgb",
    [
        (40, 175, 45),    # Healthy green
        (185, 190, 60),   # Chlorosis yellow
        (125, 70, 45),    # Blight brown
        (230, 230, 225),  # Powdery mildew white
        (190, 95, 35),    # Rust orange-brown
    ],
)
def test_disease_vision_model_handles_varied_leaf_spectra(rgb: tuple[int, int, int]) -> None:
    img = Image.new("RGB", (64, 64), color=rgb)
    buf = io.BytesIO()
    img.save(buf, format="PNG")
    out = get_disease_model().predict_image(buf.getvalue())
    assert out["predicted_disease"]
    assert 0.0 < out["confidence"] <= 1.0
    assert out["treatment_plan"]


@pytest.mark.parametrize(
    "n,p,k,ph,oc,ec,expected_band",
    [
        (25, 15, 20, 4.5, 0.2, 2.8, {"low"}),
        (85, 55, 65, 6.5, 0.9, 0.5, {"medium"}),
        (135, 85, 115, 6.6, 1.3, 0.3, {"high"}),
    ],
)
def test_soil_fertility_tiers(
    n: float, p: float, k: float, ph: float, oc: float, ec: float, expected_band: set[str]
) -> None:
    pred = get_soil_models().predict(n, p, k, ph, oc, ec, 30.0)
    assert pred["fertility_class"] in expected_band


@pytest.mark.parametrize(
    "temp,hum,rain,wind,expected_risk",
    [
        (0.5, 76.0, 2.0, 10.0, "frost"),
        (42.0, 22.0, 0.0, 14.0, "heatwave"),
        (33.5, 19.0, 0.0, 18.0, "drought"),
        (24.0, 94.0, 110.0, 38.0, "flood"),
        (24.0, 62.0, 8.0, 10.0, "none"),
    ],
)
def test_weather_risk_scenarios(
    temp: float, hum: float, rain: float, wind: float, expected_risk: str
) -> None:
    res = get_weather_risk_model().predict(temp, hum, rain, wind)
    assert res["risk_type"] == expected_risk


@pytest.mark.parametrize("commodity", ["wheat", "rice", "maize", "soybean", "cotton"])
def test_market_price_forecast_all_commodities(commodity: str) -> None:
    fc = get_market_model().forecast(commodity, horizon_days=10)
    assert fc["commodity"] == commodity
    assert len(fc["forecast"]) == 10
    assert all(pt["predicted_price_usd"] > 50.0 for pt in fc["forecast"])


@pytest.mark.parametrize("crop", ["rice", "wheat", "maize", "soybean", "cotton", "tomato", "potato", "sugarcane"])
def test_irrigation_and_fertilizer_across_crops(crop: str) -> None:
    irr = get_irrigation_model().recommend(crop, 29.0, 58.0, 10.0, 22.0, 0.0, "drip")
    assert irr["recommended_water_mm"] > 0
    fert = get_fertilizer_model().recommend(crop, 55.0, 35.0, 40.0, 6.5, 5.5)
    assert fert["nitrogen_kg_ha"] >= 10.0
    assert fert["phosphorus_kg_ha"] >= 5.0
    assert fert["potassium_kg_ha"] >= 5.0


def test_phase4_tenant_isolation_and_rbac(p4_client: TestClient) -> None:
    def _reg(role: str) -> dict:
        r = p4_client.post(
            "/api/v1/auth/register",
            json={
                "email": f"p4iso_{role}_{uuid4().hex[:6]}@agricloud.io",
                "password": "StrongPassword123!",
                "full_name": f"P4 {role}",
                "tenant_name": f"P4Org-{uuid4().hex[:5]}",
                "role_name": role,
            },
        )
        return {"Authorization": f"Bearer {r.json()['tokens']['access_token']}"}

    h_owner = _reg("farmer")
    h_other = _reg("farmer")

    farm = p4_client.post(
        "/api/v1/farms",
        headers=h_owner,
        json={"name": "Owner Farm", "region": "South", "total_area_hectares": 10, "latitude": 12.0, "longitude": 77.0},
    ).json()
    field = p4_client.post(
        "/api/v1/fields",
        headers=h_owner,
        json={
            "farm_id": farm["id"],
            "name": "Owner Field",
            "boundary_geojson": {"type": "Polygon", "coordinates": [[[77.0, 12.0], [77.01, 12.0], [77.01, 12.01], [77.0, 12.01], [77.0, 12.0]]]},
        },
    ).json()

    # Cross-tenant access blocked on Phase 4 endpoints
    assert p4_client.get(f"/api/v1/satellite/fields/{field['id']}/timeseries", headers=h_other).status_code == 404
    assert p4_client.post(f"/api/v1/satellite/fields/{field['id']}/batch-ingest", headers=h_other, json=[]).status_code == 404
    assert p4_client.get(f"/api/v1/iot/fields/{field['id']}/summary", headers=h_other).status_code == 404

    # Farmer cannot trigger MLOps retrain or benchmark
    assert p4_client.post("/api/v1/mlops/benchmark", headers=h_owner, json={"task": "crop_recommendation"}).status_code == 403
    assert p4_client.post(
        "/api/v1/mlops/retrain",
        headers=h_owner,
        json={"model_name": "crop_recommendation", "reference_values": [1, 2, 3, 4, 5], "current_values": [9, 9, 9, 9, 9]},
    ).status_code == 403


@pytest.mark.parametrize("model_name", ["crop_yield_forecasting", "soil_suitability_prediction"])
def test_phase4_retrain_regression_models(p4_client: TestClient, model_name: str) -> None:
    r = p4_client.post(
        "/api/v1/auth/register",
        json={
            "email": f"ret_{model_name}_{uuid4().hex[:5]}@agricloud.io",
            "password": "StrongPassword123!",
            "full_name": "Retrain Admin",
            "tenant_name": f"RetOrg-{uuid4().hex[:4]}",
            "role_name": "admin",
        },
    )
    h = {"Authorization": f"Bearer {r.json()['tokens']['access_token']}"}
    res = p4_client.post(
        "/api/v1/mlops/retrain",
        headers=h,
        json={"model_name": model_name, "reference_values": [1, 2, 3, 4, 5, 6], "current_values": [1, 2, 3, 4, 5, 6], "force_retrain": True},
    )
    assert res.status_code == 200
    assert res.json()["retrained"] is True
    assert res.json()["promoted"] is True
