"""Unified domain exceptions and FastAPI error handlers."""

from __future__ import annotations

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import JSONResponse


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


def register_exception_handlers(app: FastAPI) -> None:
    """Attach standardized JSON error responses to FastAPI app."""

    @app.exception_handler(AgriCloudError)
    async def handle_agricloud_error(_request: Request, exc: AgriCloudError) -> JSONResponse:
        return JSONResponse(
            status_code=exc.status_code,
            content={"detail": exc.message, "error_code": exc.code},
        )

    @app.exception_handler(HTTPException)
    async def handle_http_exception(_request: Request, exc: HTTPException) -> JSONResponse:
        return JSONResponse(
            status_code=exc.status_code,
            content={"detail": exc.detail, "error_code": "http_error"},
        )
