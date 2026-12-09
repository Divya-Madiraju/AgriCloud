"""Unified domain exceptions and standardized FastAPI error handlers."""

from __future__ import annotations

from datetime import datetime, timezone
import logging

from fastapi import FastAPI, HTTPException, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse

from backend.app.core.logging import request_id_ctx

logger = logging.getLogger(__name__)


class AgriCloudError(Exception):
    """Base domain error for AgriCloud services."""

    def __init__(self, message: str, status_code: int = 400, code: str = "domain_error") -> None:
        super().__init__(message)
        self.message = message
        self.status_code = status_code
        self.code = code


class TenantIsolationError(AgriCloudError):
    """Raised when a cross-tenant resource access is attempted."""

    def __init__(self, message: str = "Resource not accessible in active tenant") -> None:
        super().__init__(message, status_code=403, code="tenant_isolation_violation")


class ResourceNotFoundError(AgriCloudError):
    """Raised when an entity cannot be located in the current tenant."""

    def __init__(self, resource: str, identifier: str) -> None:
        super().__init__(f"{resource} '{identifier}' not found", status_code=404, code="not_found")


def build_error_payload(detail: object, error_code: str, **extra: object) -> dict:
    """Build standardized JSON error response envelope with correlation metadata."""
    payload = {
        "detail": detail,
        "error_code": error_code,
        "correlation_id": request_id_ctx.get(),
        "timestamp": datetime.now(timezone.utc).isoformat(),
    }
    if extra:
        payload.update(extra)
    return payload


def _error_payload(detail: object, error_code: str) -> dict:
    return build_error_payload(detail, error_code)


def register_exception_handlers(app: FastAPI) -> None:
    """Attach standardized JSON error responses to FastAPI app."""

    @app.exception_handler(AgriCloudError)
    async def handle_agricloud_error(_request: Request, exc: AgriCloudError) -> JSONResponse:
        return JSONResponse(
            status_code=exc.status_code,
            content=_error_payload(exc.message, exc.code),
        )

    @app.exception_handler(HTTPException)
    async def handle_http_exception(_request: Request, exc: HTTPException) -> JSONResponse:
        return JSONResponse(
            status_code=exc.status_code,
            content=_error_payload(exc.detail, "http_error"),
        )

    @app.exception_handler(RequestValidationError)
    async def handle_validation_error(_request: Request, exc: RequestValidationError) -> JSONResponse:
        return JSONResponse(
            status_code=422,
            content=_error_payload(exc.errors(), "validation_error"),
        )

    @app.exception_handler(Exception)
    async def handle_unexpected_error(request: Request, exc: Exception) -> JSONResponse:
        logger.exception("Unhandled exception on %s %s", request.method, request.url.path, exc_info=exc)
        return JSONResponse(
            status_code=500,
            content=_error_payload("Internal server error", "internal_error"),
        )
