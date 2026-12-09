"""FastAPI dependencies: JWT authentication, RBAC guards, tenant scoping, and pagination."""

from __future__ import annotations

from typing import Any, Callable, Iterable, Tuple

from fastapi import Depends, HTTPException, Query, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.orm import Session

from backend.app.core.logging import tenant_id_ctx
from backend.app.core.security import decode_token, is_jti_revoked
from backend.app.db.models.iam import Permission, Role, RolePermission, User
from backend.app.db.session import get_db

bearer_scheme = HTTPBearer(auto_error=False)


def get_current_user(
    credentials: HTTPAuthorizationCredentials | None = Depends(bearer_scheme),
    db: Session = Depends(get_db),
) -> User:
    """Authenticate Bearer JWT access token and return active User."""
    if not credentials or not credentials.credentials:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Missing authentication token",
        )
    try:
        payload = decode_token(credentials.credentials)
    except ValueError as exc:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail=str(exc),
        ) from exc

    if payload.get("type") != "access":
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid token type",
        )
    if is_jti_revoked(str(payload.get("jti", ""))):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Access token has been revoked",
        )

    user = db.query(User).filter(User.id == payload.get("sub")).first()
    if not user or not user.is_active:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Inactive or non-existent user",
        )
    tenant_id_ctx.set(user.tenant_id)
    return user


def require_roles(*allowed_roles: str) -> Callable[[User], User]:
    """Dependency factory enforcing RBAC role membership."""

    def _guard(current_user: User = Depends(get_current_user)) -> User:
        if current_user.role_name not in allowed_roles and current_user.role_name != "admin":
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail=f"Role '{current_user.role_name}' lacks permission. Required: {list(allowed_roles)}",
            )
        return current_user

    return _guard


def require_permissions(*permission_codes: str) -> Callable[[User, Session], User]:
    """Dependency factory enforcing fine-grained DB Permission codes via RolePermission mapping."""

    def _perm_guard(
        current_user: User = Depends(get_current_user),
        db: Session = Depends(get_db),
    ) -> User:
        if current_user.role_name == "admin":
            return current_user
        role_row = db.query(Role).filter(Role.name == current_user.role_name).first()
        granted = set()
        if role_row:
            rows = (
                db.query(Permission.code)
                .join(RolePermission, RolePermission.permission_id == Permission.id)
                .filter(RolePermission.role_id == role_row.id)
                .all()
            )
            granted = {r[0] for r in rows}
        missing = [p for p in permission_codes if p not in granted]
        if missing:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail=f"Missing required permissions: {missing}",
            )
        return current_user

    return _perm_guard


def pagination_params(
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=200),
) -> Tuple[int, int]:
    """Return (page, page_size) tuple for consistent API pagination."""
    return page, page_size


def list_bounds_params(
    limit: int = Query(default=100, ge=1, le=500),
    offset: int = Query(default=0, ge=0),
) -> Tuple[int, int]:
    """Return validated (limit, offset) bounds for list endpoints to prevent unbounded scans."""
    return limit, offset


def get_tenant_record_or_404(
    db: Session,
    model: type[Any],
    record_id: str | None,
    tenant_id: str,
    label: str,
) -> Any | None:
    """Validate an optional or required foreign-key record belongs to the active tenant."""
    if record_id is None:
        return None
    row = db.query(model).filter(model.id == record_id, model.tenant_id == tenant_id).first()
    if not row:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=f"{label} not found in tenant")
    return row
