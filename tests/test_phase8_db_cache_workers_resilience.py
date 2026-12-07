"""Phase 8B DB Optimization (N+1 Elimination), Redis Cache Invalidation, Resilience & Worker Reliability Tests."""

from __future__ import annotations

import time
from datetime import datetime, timezone
from uuid import uuid4

import pytest
from fastapi.testclient import TestClient

from backend.app.core.cache import TenantCacheBackend
from backend.app.core.resilience import CircuitBreaker, CircuitOpenError, retry_with_backoff
from backend.app.db.models.agriculture import Farm, Field, SoilSample
from backend.app.db.models.iam import Tenant, User
from backend.app.db.models.intelligence import SatelliteObservation, YieldPrediction
from backend.app.db.session import track_sql_queries
from backend.app.services.portfolio_service import compare_farms_performance, compute_farm_portfolio_analytics
from backend.app.workers.task_runner import BackgroundTaskRegistry, QueueBackpressureError
from data_engineering.warehouse.etl_warehouse import run_warehouse_elt


def test_n_plus_one_eliminated_constant_sql_queries(db_session, test_db_engine) -> None:
    tenant = Tenant(name="Perf Org", slug=f"perf-{uuid4().hex[:6]}", region="Punjab")
    db_session.add(tenant)
    db_session.flush()
    user = User(
        tenant_id=tenant.id,
        email=f"perf_{uuid4().hex[:6]}@agricloud.local",
        full_name="Perf Admin",
        hashed_password="pw",
        role_name="admin",
    )
    db_session.add(user)
    db_session.flush()

    # Seed 5 farms x 5 fields = 25 fields with satellite, soil & yield rows
    for f_i in range(5):
        farm = Farm(
            tenant_id=tenant.id,
            owner_user_id=user.id,
            name=f"Scale Farm {f_i}",
            region="Punjab",
            total_area_hectares=50.0,
            latitude=30.9,
            longitude=75.8,
        )
        db_session.add(farm)
        db_session.flush()
        for p_i in range(5):
            fld = Field(
                tenant_id=tenant.id,
                farm_id=farm.id,
                name=f"Plot {f_i}-{p_i}",
                area_hectares=10.0,
                boundary_geojson={"type": "Polygon", "coordinates": [[[75.8, 30.9], [75.9, 30.9], [75.9, 31.0], [75.8, 30.9]]]},
                centroid_lat=30.91,
                centroid_lon=75.85,
                current_crop="wheat",
            )
            db_session.add(fld)
            db_session.flush()
            db_session.add(
                SatelliteObservation(
                    tenant_id=tenant.id,
                    field_id=fld.id,
                    ndvi=0.72,
                    evi=0.55,
                    captured_at=datetime.now(timezone.utc),
                )
            )
            db_session.add(
                SoilSample(
                    tenant_id=tenant.id,
                    field_id=fld.id,
                    nitrogen_n=85.0,
                    phosphorus_p=45.0,
                    potassium_k=50.0,
                    ph=6.5,
                    suitability_score=80.0,
                    sampled_at=datetime.now(timezone.utc),
                )
            )
            db_session.add(
                YieldPrediction(
                    tenant_id=tenant.id,
                    field_id=fld.id,
                    crop_name="wheat",
                    predicted_yield_t_ha=5.1,
                    confidence_low_t_ha=4.6,
                    confidence_high_t_ha=5.6,
                )
            )
    db_session.commit()

    with track_sql_queries(test_db_engine) as q1:
        port = compute_farm_portfolio_analytics(db_session, tenant.id)
    assert port["field_count"] == 25
    assert q1["query_count"] <= 9, f"Expected <=9 constant SQL queries, saw {q1['query_count']}"

    with track_sql_queries(test_db_engine) as q2:
        comp = compare_farms_performance(db_session, tenant.id)
    assert len(comp) == 5
    assert q2["query_count"] <= 7, f"Expected <=7 constant SQL queries, saw {q2['query_count']}"

    with track_sql_queries(test_db_engine) as q3:
        elt = run_warehouse_elt(db_session, tenant.id)
    assert elt["facts_loaded"] == 25
    assert q3["query_count"] <= 20


def test_cache_backend_hits_ttl_and_api_invalidation(client: TestClient) -> None:
    cache = TenantCacheBackend(redis_url="redis://127.0.0.1:1/0")
    assert cache.get_or_set("k1", lambda: {"v": 42}, ttl_seconds=10) == {"v": 42}
    assert cache.get_or_set("k1", lambda: {"v": 99}, ttl_seconds=10) == {"v": 42}
    stats = cache.get_stats()
    assert stats["hits"] == 1 and stats["misses"] == 1 and stats["hit_ratio"] == 0.5
    assert cache.invalidate_prefix("k") == 1

    email = f"cache_{uuid4().hex[:8]}@agricloud.io"
    reg = client.post(
        "/api/v1/auth/register",
        json={
            "email": email,
            "password": "StrongPassword123!",
            "full_name": "Cache Admin",
            "tenant_name": "CacheOrg",
            "role_name": "admin",
        },
    ).json()
    headers = {"Authorization": f"Bearer {reg['tokens']['access_token']}"}

    p1 = client.get("/api/v1/enterprise/portfolio", headers=headers).json()
    assert p1["farm_count"] == 0

    # Creating a farm invalidates cached portfolio automatically
    client.post(
        "/api/v1/farms",
        headers=headers,
        json={
            "name": "Fresh Farm",
            "region": "Punjab",
            "total_area_hectares": 30.0,
            "latitude": 30.9,
            "longitude": 75.8,
        },
    )
    p2 = client.get("/api/v1/enterprise/portfolio", headers=headers).json()
    assert p2["farm_count"] == 1


def test_circuit_breaker_retry_backoff_and_worker_dlq_backpressure() -> None:
    cb = CircuitBreaker("test-svc", failure_threshold=2, recovery_timeout_s=0.15)
    assert cb.state == "closed"

    def _boom() -> str:
        raise ConnectionError("downstream timeout")

    with pytest.raises(ConnectionError):
        cb.call(_boom)
    assert cb.state == "closed"

    with pytest.raises(ConnectionError):
        cb.call(_boom)
    assert cb.state == "open"

    # Open circuit uses fallback cleanly without executing failing call
    assert cb.call(_boom, fallback=lambda: "degraded-default") == "degraded-default"
    with pytest.raises(CircuitOpenError):
        cb.call(_boom)

    # Half-open recovery
    time.sleep(0.18)
    assert cb.state == "half_open"
    assert cb.call(lambda: "recovered") == "recovered"
    assert cb.state == "closed"

    attempts = {"n": 0}

    def _flaky() -> str:
        attempts["n"] += 1
        if attempts["n"] < 2:
            raise RuntimeError("transient")
        return "ok"

    assert retry_with_backoff(_flaky, max_retries=2, base_delay_s=0.005, timeout_s=1.0) == "ok"

    # Worker idempotency, DLQ & parallel batch scaling
    reg = BackgroundTaskRegistry(max_queue_depth=10)
    calls = {"cnt": 0}

    def _ok_task(p: dict) -> dict:
        calls["cnt"] += 1
        return {"v": p.get("x", 1) * 2}

    reg.register("ok.task", _ok_task)
    reg.register("fail.task", lambda _p: (_ for _ in ()).throw(ValueError("bad job payload")))

    j1 = reg.dispatch("ok.task", "t1", {"x": 5}, idempotency_key="job-k1")
    j2 = reg.dispatch("ok.task", "t1", {"x": 5}, idempotency_key="job-k1")
    assert j1.job_id == j2.job_id and calls["cnt"] == 1

    failed = reg.dispatch("fail.task", "t1", {}, max_retries=1, retry_backoff_s=0.005)
    assert failed.status == "failed"
    assert len(reg.get_dlq("t1")) == 1

    batch = reg.dispatch_parallel_batch("ok.task", "t1", [{"x": 1}, {"x": 2}, {"x": 3}], max_workers=3)
    assert [b.result["v"] for b in batch] == [2, 4, 6]
    assert reg.get_queue_stats()["succeeded"] == 4

    sat = BackgroundTaskRegistry(max_queue_depth=0)
    sat.register("ok.task", _ok_task)
    with pytest.raises(QueueBackpressureError):
        sat.dispatch("ok.task", "t1", {})
