"""Phase 8A Security & API Governance Tests: OIDC, JTI Revocation, Permissions, Idempotency, Abuse & Error Contracts."""

from __future__ import annotations

from uuid import uuid4

import pytest
from fastapi.testclient import TestClient

from backend.app.core.config import Settings
from backend.app.core.governance import AbuseDetector
from backend.app.core.security import mint_oidc_id_token


def test_production_secret_validation_posture() -> None:
    dev_cfg = Settings(AGRICLOUD_ENV="development")
    warnings = dev_cfg.validate_production_posture()
    assert len(warnings) >= 1

    with pytest.raises(ValueError, match="Insecure production configuration"):
        Settings(AGRICLOUD_ENV="production").validate_production_posture()

    strong = Settings(
        AGRICLOUD_ENV="production",
        SECRET_KEY="x" * 48,
        OIDC_SHARED_SECRET="y" * 48,
    )
    assert strong.validate_production_posture() == []


def test_oidc_sso_exchange_and_jwt_logout_jti_revocation(client: TestClient) -> None:
    sso_email = f"sso_{uuid4().hex[:8]}@enterprise-coop.org"
    id_tok = mint_oidc_id_token(email=sso_email, full_name="Enterprise Analyst", role="analyst")

    res = client.post(
        "/api/v1/auth/oidc/token",
        json={"id_token": id_tok, "tenant_name": "SSO Cooperative"},
    )
    assert res.status_code == 200
    body = res.json()
    access = body["tokens"]["access_token"]
    refresh = body["tokens"]["refresh_token"]
    assert body["user"]["email"] == sso_email

    # Audit log recorded SSO login
    audits = client.get("/api/v1/auth/audit-logs", headers={"Authorization": f"Bearer {access}"})
    assert audits.status_code == 200
    assert any(item["action"] == "user.oidc_login" for item in audits.json()["items"])

    # Invalid OIDC token fails cleanly with 401
    bad_oidc = client.post("/api/v1/auth/oidc/token", json={"id_token": "x" * 25})
    assert bad_oidc.status_code == 401
    assert "correlation_id" in bad_oidc.json()

    # Logout immediately revokes the active access token JTI
    out = client.post(
        "/api/v1/auth/logout",
        headers={"Authorization": f"Bearer {access}"},
        json={"refresh_token": refresh},
    )
    assert out.status_code == 200

    reused_access = client.get("/api/v1/auth/me", headers={"Authorization": f"Bearer {access}"})
    assert reused_access.status_code == 401
    assert "revoked" in reused_access.json()["detail"].lower()


def test_idempotency_key_replay_conflict_payload_guard_and_headers(client: TestClient) -> None:
    from tests.conftest import provision_test_user

    reg = provision_test_user(client, role="admin", org="GovFarmOrg")
    headers = {"Authorization": f"Bearer {reg['tokens']['access_token']}"}

    idem_key = f"farm-create-{uuid4().hex[:8]}"
    payload_a = {
        "name": "Idempotent Orchard",
        "region": "Maharashtra",
        "total_area_hectares": 45.0,
        "latitude": 19.99,
        "longitude": 73.78,
    }
    first = client.post(
        "/api/v1/farms",
        headers={**headers, "Idempotency-Key": idem_key, "X-Correlation-ID": "corr-p8-123"},
        json=payload_a,
    )
    assert first.status_code == 201
    assert first.headers.get("X-API-Version") == "v1"
    assert first.headers.get("X-Correlation-ID") == "corr-p8-123"
    farm_id = first.json()["id"]

    # Replay with exact payload returns cached entity without duplicate DB insert
    replay = client.post(
        "/api/v1/farms",
        headers={**headers, "Idempotency-Key": idem_key},
        json=payload_a,
    )
    assert replay.status_code == 201
    assert replay.headers.get("X-Idempotency-Replayed") == "true"
    assert replay.json()["id"] == farm_id

    # Reusing same Idempotency-Key with modified payload returns 409 Conflict
    conflict = client.post(
        "/api/v1/farms",
        headers={**headers, "Idempotency-Key": idem_key},
        json={**payload_a, "name": "Different Orchard"},
    )
    assert conflict.status_code == 409
    assert conflict.json()["error_code"] == "idempotency_conflict"
    assert "correlation_id" in conflict.json() and "timestamp" in conflict.json()

    # Oversized JSON header triggers 413 Payload Too Large cleanly
    too_big = client.post(
        "/api/v1/farms",
        headers={**headers, "Content-Length": str(5 * 1024 * 1024)},
        json=payload_a,
    )
    assert too_big.status_code == 413
    assert too_big.json()["error_code"] == "payload_too_large"
    assert "correlation_id" in too_big.json() and "timestamp" in too_big.json()


def test_api_abuse_detection_unit_and_middleware_throttle(client: TestClient) -> None:
    detector = AbuseDetector(threshold_4xx=3, window_seconds=60, block_seconds=10)
    assert detector.is_blocked("attacker")[0] is False
    detector.record_status("attacker", 401)
    detector.record_status("attacker", 401)
    detector.record_status("attacker", 403)
    blocked, retry = detector.is_blocked("attacker")
    assert blocked is True and retry >= 1
    assert detector.get_stats()["total_abuse_blocks"] == 1

    # Middleware burst triggers 429 abuse_detected when probing unauthorized endpoints >= threshold
    got_429 = False
    for _ in range(45):
        r = client.get("/api/v1/farms")
        if r.status_code == 429 and r.json().get("error_code") == "abuse_detected":
            assert "correlation_id" in r.json() and "timestamp" in r.json()
            got_429 = True
            break
    assert got_429 is True


def test_unhandled_exception_returns_sanitized_json_envelope_and_logs(capsys) -> None:
    from backend.app.main import create_app

    probe_app = create_app()

    @probe_app.get("/_test/unhandled-failure")
    def _boom() -> dict:
        raise RuntimeError("postgresql://dbuser:supersecret@db:5432/prod failure")

    with TestClient(probe_app, raise_server_exceptions=False) as tc:
        res = tc.get("/_test/unhandled-failure", headers={"X-Correlation-ID": "corr-500-check"})

    assert res.status_code == 500
    body = res.json()
    assert body["detail"] == "Internal server error"
    assert body["error_code"] == "internal_error"
    assert body["correlation_id"] == "corr-500-check"
    assert "timestamp" in body and body["timestamp"]
    assert "supersecret" not in res.text
    assert "RuntimeError" not in res.text

    log_out = capsys.readouterr().out
    assert "Unhandled exception on GET /_test/unhandled-failure" in log_out
    assert "corr-500-check" in log_out
