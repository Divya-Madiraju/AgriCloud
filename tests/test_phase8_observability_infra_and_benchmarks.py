"""Phase 8C Observability, Readiness, Backup Integrity, Cloud Infra & Workload Benchmark Tests."""

from __future__ import annotations

import json
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from uuid import uuid4

import yaml
from fastapi.testclient import TestClient

from data_engineering.streaming.kafka_engine import PartitionedStreamBroker
from ml.multimodal.fusion_pipeline import get_multimodal_model
from ml.pipelines.crop_recommender import get_crop_recommender

ROOT = Path(__file__).resolve().parent.parent


def _auth(client: TestClient, role: str = "admin") -> dict[str, str]:
    email = f"p8_{uuid4().hex[:8]}@agricloud.io"
    reg = client.post(
        "/api/v1/auth/register",
        json={
            "email": email,
            "password": "StrongPassword123!",
            "full_name": f"Ops {role}",
            "tenant_name": f"OpsOrg-{uuid4().hex[:6]}",
            "role_name": role,
            "region": "Punjab",
        },
    )
    assert reg.status_code == 201
    return {"Authorization": f"Bearer {reg.json()['tokens']['access_token']}"}


def test_tracing_readiness_metrics_and_backup_verify(client: TestClient, tmp_path, monkeypatch) -> None:
    monkeypatch.chdir(tmp_path)
    admin_hdr = _auth(client, role="admin")
    farmer_hdr = _auth(client, role="farmer")

    # W3C traceparent propagation + /health/ready + Prometheus /metrics
    custom_trace = "4bf92f3577b34da6a3ce929d0e0e4736"
    ready = client.get(
        "/health/ready",
        headers={"traceparent": f"00-{custom_trace}-00f067aa0ba902b7-01"},
    )
    assert ready.status_code == 200
    assert ready.json()["ready"] is True
    assert ready.headers.get("X-Trace-ID") == custom_trace
    assert ready.headers.get("traceparent", "").startswith(f"00-{custom_trace}-")

    prom = client.get("/metrics")
    assert prom.status_code == 200
    assert "agricloud_http_requests_total" in prom.text

    # Seed a lake partition + ML experiment artifact, then verify backup integrity via RBAC-protected endpoint
    assert client.post("/api/v1/admin/resilience/backup-verify", headers=farmer_hdr).status_code == 403

    client.post(
        "/api/v1/data-platform/lake/ingest-bronze",
        headers=admin_hdr,
        json={"domain": "iot", "records": [{"field_id": "f1", "ph": 6.6}]},
    )
    client.post(
        "/api/v1/mlops/experiments/run",
        headers=admin_hdr,
        json={"experiment_name": "p8-verify", "model_name": "crop_recommendation", "seed": 7},
    )

    verify = client.post("/api/v1/admin/resilience/backup-verify", headers=admin_hdr)
    assert verify.status_code == 200
    vbody = verify.json()
    assert vbody["database_ok"] is True
    assert vbody["integrity_ok"] is True
    assert vbody["lake_partitions_verified"] >= 1
    assert vbody["model_artifacts_verified"] >= 1

    health = client.get("/api/v1/admin/system-health", headers=admin_hdr)
    assert health.status_code == 200
    hbody = health.json()
    assert hbody["database_healthy"] is True
    assert hbody["tracing"]["recorded_spans"] >= 1


def test_phase8_cloud_infra_hpa_resources_and_dashboard() -> None:
    dash8 = json.loads((ROOT / "infra/grafana-dashboard-phase8.json").read_text(encoding="utf-8"))
    assert dash8["uid"] == "agricloud-ops-phase8"
    assert len(dash8["panels"]) == 8

    hpa = yaml.safe_load((ROOT / "k8s/hpa.yaml").read_text(encoding="utf-8"))
    assert hpa["kind"] == "HorizontalPodAutoscaler"
    assert hpa["spec"]["maxReplicas"] >= 10

    k8s_docs = list(yaml.safe_load_all((ROOT / "k8s/deployment.yaml").read_text(encoding="utf-8")))
    dep = k8s_docs[0]
    api_ctr = dep["spec"]["template"]["spec"]["containers"][0]
    assert "resources" in api_ctr and "startupProbe" in api_ctr
    assert api_ctr["readinessProbe"]["httpGet"]["path"] == "/health/ready"
    assert (ROOT / "docs/DISASTER_RECOVERY.md").exists()


def test_concurrent_tenant_workload_kafka_and_ml_benchmarks(client: TestClient, tmp_path) -> None:
    # 1. Concurrent multi-tenant HTTP workload across 4 tenants
    tenant_headers = [_auth(client, role="admin") for _ in range(4)]

    def _tenant_burst(hdr: dict[str, str]) -> list[int]:
        statuses = []
        statuses.append(client.get("/api/v1/enterprise/portfolio", headers=hdr).status_code)
        statuses.append(client.get("/api/v1/enterprise/portfolio", headers=hdr).status_code)
        statuses.append(client.get("/api/v1/farms", headers=hdr).status_code)
        return statuses

    t_api = time.perf_counter()
    with ThreadPoolExecutor(max_workers=4) as pool:
        all_codes = list(pool.map(_tenant_burst, tenant_headers))
    api_ms = (time.perf_counter() - t_api) * 1000.0
    assert all(code == 200 for codes in all_codes for code in codes)
    assert api_ms < 5000.0

    # 2. Kafka WAL produce + consume throughput benchmark (100 messages)
    broker = PartitionedStreamBroker(storage_dir=tmp_path / "bench_streams", default_partitions=4)
    t_k = time.perf_counter()
    for idx in range(100):
        broker.produce("iot.bench", f"sensor-{idx % 12}", {"metric_name": "soil_moisture", "metric_value": 28.0 + (idx % 10)})
    consumed = broker.consume_group("iot.bench", consumer_group="bench-cg", max_records=200, commit=True)
    k_ms = (time.perf_counter() - t_k) * 1000.0
    assert consumed["consumed_count"] == 100
    assert broker.get_topic_metrics("iot.bench", "bench-cg")["total_lag"] == 0
    assert k_ms < 3000.0

    # 3. ML inference latency benchmark (50 predictions across crop + multimodal)
    crop_m = get_crop_recommender()
    mm_m = get_multimodal_model()
    sample_mm = {
        "ndvi_mean": 0.72,
        "ndvi_delta": 0.02,
        "evi": 0.56,
        "avg_temp_c": 24.5,
        "rainfall_mm": 145.0,
        "gdd_accumulated": 1550.0,
        "soil_n": 85.0,
        "soil_p": 46.0,
        "soil_k": 50.0,
        "soil_ph": 6.5,
        "soil_suitability": 82.0,
        "iot_moisture_avg_pct": 31.0,
        "area_hectares": 12.0,
        "historical_yield_t_ha": 5.1,
        "market_price_usd": 300.0,
        "demand_index": 1.1,
    }
    t_ml = time.perf_counter()
    for _ in range(50):
        crop_m.predict(85, 45, 50, 24.0, 80.0, 6.5, 180.0)
        mm_m.predict(sample_mm)
    ml_ms = (time.perf_counter() - t_ml) * 1000.0
    assert ml_ms < 5000.0
