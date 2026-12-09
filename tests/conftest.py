"""Pytest fixtures providing isolated test database and FastAPI TestClient."""

from __future__ import annotations

from pathlib import Path
from typing import Generator

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, event
from sqlalchemy.orm import Session, sessionmaker

from backend.app.core.cache import GLOBAL_CACHE
from backend.app.core.governance import ACTIVE_ABUSE_DETECTORS, ACTIVE_IDEMPOTENCY_STORES
from backend.app.core.rate_limit import ACTIVE_LIMITERS
from backend.app.core.security import mint_oidc_id_token
from backend.app.schemas.iam import PUBLIC_REGISTER_ROLES
from backend.app.db.base import Base
import backend.app.db.models  # noqa: F401
from backend.app.db.seed import seed_reference_data
from backend.app.db.session import get_db
from backend.app.main import app


@pytest.fixture(scope="session")
def test_db_engine(tmp_path_factory: pytest.TempPathFactory):
    db_file = Path(tmp_path_factory.mktemp("db")) / "test_agricloud.db"
    engine = create_engine(f"sqlite:///{db_file}", connect_args={"check_same_thread": False})

    @event.listens_for(engine, "connect")
    def _fk(dbapi_conn, _conn_record):
        cur = dbapi_conn.cursor()
        cur.execute("PRAGMA foreign_keys=ON")
        cur.close()

    Base.metadata.create_all(bind=engine)
    TestingSession = sessionmaker(autocommit=False, autoflush=False, bind=engine)
    db = TestingSession()
    try:
        seed_reference_data(db)
    finally:
        db.close()
    return engine


@pytest.fixture()
def db_session(test_db_engine) -> Generator[Session, None, None]:
    TestingSession = sessionmaker(autocommit=False, autoflush=False, bind=test_db_engine)
    db = TestingSession()
    try:
        yield db
    finally:
        db.close()


def _reset_runtime_state() -> None:
    for limiter in ACTIVE_LIMITERS:
        limiter.clear()
    for det in ACTIVE_ABUSE_DETECTORS:
        det.clear()
    for store in ACTIVE_IDEMPOTENCY_STORES:
        store.clear()
    GLOBAL_CACHE.clear()


@pytest.fixture()
def client(test_db_engine) -> Generator[TestClient, None, None]:
    _reset_runtime_state()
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
    _reset_runtime_state()


def provision_test_user(
    tc: TestClient,
    role: str = "farmer",
    org: str = "AgriOrg",
    region: str = "South Asia",
    email: str | None = None,
) -> dict:
    """Register public roles via /auth/register or provision privileged roles via signed enterprise OIDC."""
    from uuid import uuid4

    user_email = email or f"{role}_{uuid4().hex[:8]}@agricloud.io"
    tenant_name = f"{org}-{uuid4().hex[:5]}"
    if role in PUBLIC_REGISTER_ROLES:
        res = tc.post(
            "/api/v1/auth/register",
            json={
                "email": user_email,
                "password": "StrongPassword123!",
                "full_name": f"Test {role}",
                "tenant_name": tenant_name,
                "role_name": role,
                "region": region,
            },
        )
        assert res.status_code == 201, res.text
        return res.json()

    id_tok = mint_oidc_id_token(email=user_email, full_name=f"SSO {role}", role=role)
    res = tc.post(
        "/api/v1/auth/oidc/token",
        json={"id_token": id_tok, "tenant_name": tenant_name},
    )
    assert res.status_code == 200, res.text
    return res.json()
