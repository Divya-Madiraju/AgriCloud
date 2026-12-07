"""Phase 5D Tests: Infrastructure YAML/JSON Validation, Persistence Reload & Enterprise Matrix."""

from __future__ import annotations

import json
from pathlib import Path
from uuid import uuid4

import pytest
import yaml
from fastapi.testclient import TestClient
from sqlalchemy.orm import sessionmaker

from backend.app.db.models.agriculture import Farm
from backend.app.services.enterprise_admin_service import PLAN_QUOTAS
from backend.app.services.portfolio_service import CROP_INPUT_COST_USD_HA, forecast_crop_profitability_portfolio

ROOT = Path(__file__).resolve().parent.parent


@pytest.mark.parametrize(
    "rel_path",
    [
        "infra/docker-compose.yml",
        "infra/prometheus.yml",
        "k8s/deployment.yaml",
        "helm/Chart.yaml",
        "helm/values.yaml",
        ".github/workflows/ci.yml",
    ],
)
def test_infrastructure_yaml_configs_valid(rel_path: str) -> None:
    target = ROOT / rel_path
    assert target.exists()
    docs = list(yaml.safe_load_all(target.read_text(encoding="utf-8")))
    assert len(docs) >= 1
    assert all(isinstance(d, dict) for d in docs)


def test_grafana_dashboard_and_helm_templates_present() -> None:
    dash = json.loads((ROOT / "infra/grafana-dashboard.json").read_text(encoding="utf-8"))
    assert dash["uid"] == "agricloud-ops-v1"
    assert len(dash["panels"]) == 4
    assert (ROOT / "helm/templates/deployment.yaml").exists()
    assert (ROOT / "helm/templates/service.yaml").exists()
    assert (ROOT / "infra/nginx.conf").exists()
    assert (ROOT / "infra/Dockerfile.backend").exists()
    assert (ROOT / "infra/Dockerfile.frontend").exists()


@pytest.mark.parametrize("plan_tier", ["starter", "professional", "enterprise"])
def test_subscription_plan_quotas_hierarchy(plan_tier: str) -> None:
    q = PLAN_QUOTAS[plan_tier]
    assert q["max_users"] > 0
    assert q["max_farms"] > 0
    assert q["max_iot_devices"] > 0
    assert q["monthly_api_quota"] > 0
    assert PLAN_QUOTAS["enterprise"]["max_users"] > PLAN_QUOTAS["professional"]["max_users"] > PLAN_QUOTAS["starter"]["max_users"]


@pytest.mark.parametrize("area_ha", [5.0, 25.0, 100.0])
def test_crop_profitability_scales_linearly_with_area(area_ha: float) -> None:
    res = forecast_crop_profitability_portfolio(area_hectares=area_ha)
    assert res["area_hectares"] == area_ha
    assert len(res["scenarios"]) == len(CROP_INPUT_COST_USD_HA)
    for sc in res["scenarios"]:
        assert sc["total_cost_usd"] == round(area_ha * sc["input_cost_usd_ha"], 2)


def test_database_persistence_across_independent_sessions(client: TestClient, test_db_engine) -> None:
    reg = client.post(
        "/api/v1/auth/register",
        json={
            "email": f"persist_{uuid4().hex[:8]}@agricloud.io",
            "password": "StrongPassword123!",
            "full_name": "Persistence Tester",
            "tenant_name": f"PersistOrg-{uuid4().hex[:4]}",
            "role_name": "farmer",
        },
    )
    headers = {"Authorization": f"Bearer {reg.json()['tokens']['access_token']}"}
    farm = client.post(
        "/api/v1/farms",
        headers=headers,
        json={"name": "Persisted Valley", "region": "Punjab", "total_area_hectares": 33.5, "latitude": 30.9, "longitude": 75.8},
    ).json()

    SessionCheck = sessionmaker(bind=test_db_engine)
    with SessionCheck() as fresh_db:
        row = fresh_db.query(Farm).filter(Farm.id == farm["id"]).first()
        assert row is not None
        assert row.name == "Persisted Valley"
        assert row.total_area_hectares == 33.5
