"""AgriCloud FastAPI Application Entrypoint."""

from __future__ import annotations

import time
from contextlib import asynccontextmanager
from datetime import datetime, timezone
from uuid import uuid4

from fastapi import FastAPI, Request, WebSocket, WebSocketDisconnect
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import PlainTextResponse
from prometheus_client import generate_latest
from sqlalchemy import text

from backend.app.api.v1.router import api_v1_router
from backend.app.core.config import get_settings
from backend.app.core.exceptions import register_exception_handlers
from backend.app.core.governance import ApiGovernanceMiddleware
from backend.app.core.logging import configure_logging, request_id_ctx
from backend.app.core.metrics import HTTP_REQUEST_LATENCY_SECONDS, HTTP_REQUESTS_TOTAL
from backend.app.core.rate_limit import RateLimitMiddleware
from backend.app.db.base import Base
from backend.app.db.seed import seed_reference_data
from backend.app.db.session import SessionLocal, engine
import backend.app.db.models  # noqa: F401
from backend.app.schemas.common import HealthResponse


@asynccontextmanager
async def lifespan(_app: FastAPI):
    """Ensure schema tables exist and reference agronomic/RBAC data is seeded."""
    configure_logging()
    Base.metadata.create_all(bind=engine)
    db = SessionLocal()
    try:
        seed_reference_data(db)
    finally:
        db.close()
    yield


def create_app() -> FastAPI:
    """FastAPI application factory."""
    settings = get_settings()
    app = FastAPI(
        title=settings.app_name,
        version=settings.app_version,
        description="Enterprise multi-tenant AI, ML, IoT, Geospatial & Supply Chain Agriculture Cloud",
        lifespan=lifespan,
    )

    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origins,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )
    app.add_middleware(RateLimitMiddleware)
    app.add_middleware(ApiGovernanceMiddleware)
    register_exception_handlers(app)

    @app.middleware("http")
    async def observability_middleware(request: Request, call_next):
        req_id = request.headers.get("X-Correlation-ID") or request.headers.get("X-Request-ID") or str(uuid4())
        request_id_ctx.set(req_id)
        start = time.perf_counter()
        response = await call_next(request)
        elapsed = time.perf_counter() - start
        path = request.url.path
        HTTP_REQUESTS_TOTAL.labels(method=request.method, path=path, status=str(response.status_code)).inc()
        HTTP_REQUEST_LATENCY_SECONDS.labels(method=request.method, path=path).observe(elapsed)
        response.headers["X-Request-ID"] = req_id
        response.headers["X-Correlation-ID"] = req_id
        return response

    @app.get("/health", response_model=HealthResponse, tags=["System"])
    def health_check() -> HealthResponse:
        db_status = "healthy"
        try:
            with engine.connect() as conn:
                conn.execute(text("SELECT 1"))
        except Exception:
            db_status = "degraded"
        return HealthResponse(
            status="ok" if db_status == "healthy" else "degraded",
            version=settings.app_version,
            environment=settings.environment,
            database=db_status,
            timestamp=datetime.now(timezone.utc),
        )

    @app.get("/metrics", response_class=PlainTextResponse, tags=["System"])
    def prometheus_metrics() -> PlainTextResponse:
        return PlainTextResponse(generate_latest().decode("utf-8"))

    @app.websocket("/ws/telemetry")
    async def iot_telemetry_ws(websocket: WebSocket) -> None:
        """Real-time WebSocket stream echoing IoT telemetry acknowledgements."""
        await websocket.accept()
        try:
            while True:
                payload = await websocket.receive_json()
                await websocket.send_json({"status": "acked", "received": payload})
        except WebSocketDisconnect:
            return

    app.include_router(api_v1_router, prefix=settings.api_v1_prefix)
    return app


app = create_app()
