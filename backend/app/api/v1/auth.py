"""Module 01: Identity & Access Management (JWT, Refresh Rotation, RBAC, API Keys, Audit Logs)."""

from __future__ import annotations

import re
from datetime import datetime, timezone
from uuid import uuid4

from fastapi import APIRouter, Depends, HTTPException, Request, status
from pydantic import BaseModel, Field as PydanticField
from sqlalchemy.orm import Session

from backend.app.api.deps import bearer_scheme, get_current_user, pagination_params, require_roles
from backend.app.core.config import get_settings
from backend.app.core.security import (
    create_access_token,
    create_refresh_token,
    decode_token,
    generate_api_key,
    hash_password,
    hash_token,
    revoke_access_jti,
    verify_oidc_id_token,
    verify_password,
)
from backend.app.db.models.iam import ApiKey, AuditLog, RefreshToken, Tenant, User
from backend.app.db.seed import seed_reference_data
from backend.app.db.session import get_db
from backend.app.schemas.common import MessageResponse, PaginatedResponse
from backend.app.schemas.iam import (
    ALLOWED_ROLES,
    PUBLIC_REGISTER_ROLES,
    ApiKeyCreateRequest,
    ApiKeyOut,
    AuditLogOut,
    AuthResponse,
    LoginRequest,
    RefreshTokenRequest,
    RegisterRequest,
    RoleUpdateRequest,
    TokenPairResponse,
    UserOut,
)
from backend.app.services.audit_service import record_audit

router = APIRouter(prefix="/auth", tags=["01. Identity & Access Management"])


def _slugify(name: str) -> str:
    slug = re.sub(r"[^a-z0-9]+", "-", name.lower()).strip("-")
    return f"{slug or 'org'}-{uuid4().hex[:6]}"


@router.post("/register", response_model=AuthResponse, status_code=status.HTTP_201_CREATED)
def register(payload: RegisterRequest, request: Request, db: Session = Depends(get_db)) -> AuthResponse:
    """Register a new user and multi-tenant organization, returning JWT access + refresh pair."""
    if payload.role_name not in ALLOWED_ROLES:
        raise HTTPException(status_code=422, detail=f"Invalid role '{payload.role_name}'")
    if payload.role_name not in PUBLIC_REGISTER_ROLES:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail=f"Public registration is not permitted for privileged role '{payload.role_name}'",
        )

    if db.query(User).filter(User.email == payload.email.lower()).first():
        raise HTTPException(status_code=409, detail="Email already registered")

    seed_reference_data(db)

    tenant = Tenant(
        name=payload.tenant_name,
        slug=_slugify(payload.tenant_name),
        region=payload.region,
    )
    db.add(tenant)
    db.flush()

    user = User(
        tenant_id=tenant.id,
        email=payload.email.lower(),
        full_name=payload.full_name,
        hashed_password=hash_password(payload.password),
        role_name=payload.role_name,
        region=payload.region,
        language=payload.language,
    )
    db.add(user)
    db.flush()

    settings = get_settings()
    access = create_access_token(user.id, tenant.id, user.role_name)
    refresh_meta = create_refresh_token(user.id, tenant.id)

    db.add(
        RefreshToken(
            tenant_id=tenant.id,
            user_id=user.id,
            jti=refresh_meta["jti"],
            family_id=refresh_meta["family_id"],
            token_hash=refresh_meta["token_hash"],
            expires_at=refresh_meta["expires_at"],
        )
    )
    record_audit(
        db,
        tenant_id=tenant.id,
        actor_user_id=user.id,
        action="user.registered",
        resource_type="user",
        resource_id=user.id,
        ip_address=request.client.host if request.client else None,
        details={"role": user.role_name, "tenant": tenant.name},
    )
    db.commit()
    db.refresh(user)

    return AuthResponse(
        user=UserOut.model_validate(user),
        tokens=TokenPairResponse(
            access_token=access,
            refresh_token=refresh_meta["token"],
            expires_in=settings.access_token_expire_minutes * 60,
        ),
    )


@router.post("/login", response_model=AuthResponse)
def login(payload: LoginRequest, request: Request, db: Session = Depends(get_db)) -> AuthResponse:
    """Authenticate user credentials and issue rotated JWT token pair."""
    user = db.query(User).filter(User.email == payload.email.lower()).first()
    if not user or not verify_password(payload.password, user.hashed_password):
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid email or password")
    if not user.is_active:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="User account disabled")

    settings = get_settings()
    user.last_login_at = datetime.now(timezone.utc)
    access = create_access_token(user.id, user.tenant_id, user.role_name)
    refresh_meta = create_refresh_token(user.id, user.tenant_id)
    db.add(
        RefreshToken(
            tenant_id=user.tenant_id,
            user_id=user.id,
            jti=refresh_meta["jti"],
            family_id=refresh_meta["family_id"],
            token_hash=refresh_meta["token_hash"],
            expires_at=refresh_meta["expires_at"],
        )
    )
    record_audit(
        db,
        tenant_id=user.tenant_id,
        actor_user_id=user.id,
        action="user.login",
        resource_type="user",
        resource_id=user.id,
        ip_address=request.client.host if request.client else None,
    )
    db.commit()
    db.refresh(user)

    return AuthResponse(
        user=UserOut.model_validate(user),
        tokens=TokenPairResponse(
            access_token=access,
            refresh_token=refresh_meta["token"],
            expires_in=settings.access_token_expire_minutes * 60,
        ),
    )


@router.post("/refresh", response_model=TokenPairResponse)
def refresh_tokens(payload: RefreshTokenRequest, db: Session = Depends(get_db)) -> TokenPairResponse:
    """Rotate refresh token; revoke entire token family if reuse is detected."""
    try:
        decoded = decode_token(payload.refresh_token)
    except ValueError as exc:
        raise HTTPException(status_code=401, detail=str(exc)) from exc

    if decoded.get("type") != "refresh":
        raise HTTPException(status_code=401, detail="Invalid refresh token")

    token_row = db.query(RefreshToken).filter(RefreshToken.jti == decoded.get("jti")).first()
    if not token_row or token_row.token_hash != hash_token(payload.refresh_token):
        raise HTTPException(status_code=401, detail="Refresh token not recognized")

    now = datetime.now(timezone.utc)
    if token_row.revoked_at is not None:
        # Refresh token reuse detected: revoke entire family
        db.query(RefreshToken).filter(
            RefreshToken.family_id == token_row.family_id,
            RefreshToken.revoked_at.is_(None),
        ).update({"revoked_at": now})
        db.commit()
        raise HTTPException(status_code=401, detail="Refresh token reuse detected; session revoked")

    user = db.query(User).filter(User.id == token_row.user_id).first()
    if not user or not user.is_active:
        raise HTTPException(status_code=401, detail="Inactive user")

    settings = get_settings()
    new_refresh = create_refresh_token(user.id, user.tenant_id, family_id=token_row.family_id)
    token_row.revoked_at = now
    token_row.replaced_by_jti = new_refresh["jti"]
    db.add(
        RefreshToken(
            tenant_id=user.tenant_id,
            user_id=user.id,
            jti=new_refresh["jti"],
            family_id=new_refresh["family_id"],
            token_hash=new_refresh["token_hash"],
            expires_at=new_refresh["expires_at"],
        )
    )
    db.commit()

    return TokenPairResponse(
        access_token=create_access_token(user.id, user.tenant_id, user.role_name),
        refresh_token=new_refresh["token"],
        expires_in=settings.access_token_expire_minutes * 60,
    )


@router.get("/me", response_model=UserOut)
def get_me(current_user: User = Depends(get_current_user)) -> UserOut:
    return UserOut.model_validate(current_user)


class OidcTokenExchangeRequest(BaseModel):
    id_token: str = PydanticField(..., min_length=20)
    tenant_name: str = PydanticField(default="Enterprise SSO Org", max_length=150)


@router.post("/oidc/token", response_model=AuthResponse)
def oidc_token_exchange(
    payload: OidcTokenExchangeRequest,
    request: Request,
    db: Session = Depends(get_db),
) -> AuthResponse:
    """Exchange a signed OAuth2/OIDC enterprise ID assertion for AgriCloud tenant JWTs."""
    try:
        claims = verify_oidc_id_token(payload.id_token)
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail=str(exc)) from exc

    seed_reference_data(db)
    email = str(claims["email"]).lower()
    role_claim = str(claims.get("role", "analyst"))
    role_name = role_claim if role_claim in ALLOWED_ROLES else "analyst"

    user = db.query(User).filter(User.email == email).first()
    if not user:
        slug_hint = claims.get("tenant_slug")
        tenant = db.query(Tenant).filter(Tenant.slug == slug_hint).first() if slug_hint else None
        if not tenant:
            tenant = Tenant(name=payload.tenant_name, slug=_slugify(payload.tenant_name), region="global")
            db.add(tenant)
            db.flush()
        user = User(
            tenant_id=tenant.id,
            email=email,
            full_name=str(claims.get("name", email.split("@")[0])),
            hashed_password=hash_password(generate_api_key()),
            role_name=role_name,
            is_verified=bool(claims.get("email_verified", True)),
        )
        db.add(user)
        db.flush()
    elif not user.is_active:
        raise HTTPException(status_code=403, detail="SSO user account is disabled")

    settings = get_settings()
    user.last_login_at = datetime.now(timezone.utc)
    access = create_access_token(user.id, user.tenant_id, user.role_name, extra_claims={"auth_method": "oidc"})
    refresh_meta = create_refresh_token(user.id, user.tenant_id)
    db.add(
        RefreshToken(
            tenant_id=user.tenant_id,
            user_id=user.id,
            jti=refresh_meta["jti"],
            family_id=refresh_meta["family_id"],
            token_hash=refresh_meta["token_hash"],
            expires_at=refresh_meta["expires_at"],
        )
    )
    record_audit(
        db,
        tenant_id=user.tenant_id,
        actor_user_id=user.id,
        action="user.oidc_login",
        resource_type="user",
        resource_id=user.id,
        ip_address=request.client.host if request.client else None,
        details={"issuer": claims.get("iss"), "role": user.role_name},
    )
    db.commit()
    db.refresh(user)
    return AuthResponse(
        user=UserOut.model_validate(user),
        tokens=TokenPairResponse(
            access_token=access,
            refresh_token=refresh_meta["token"],
            expires_in=settings.access_token_expire_minutes * 60,
        ),
    )


@router.post("/logout", response_model=MessageResponse)
def logout(
    payload: RefreshTokenRequest,
    credentials=Depends(bearer_scheme),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> MessageResponse:
    """Revoke both active refresh token and current access JWT JTI on logout."""
    if credentials and credentials.credentials:
        try:
            decoded_access = decode_token(credentials.credentials)
            revoke_access_jti(str(decoded_access.get("jti", "")), decoded_access.get("exp"))
        except ValueError:
            pass
    token_hash = hash_token(payload.refresh_token)
    row = db.query(RefreshToken).filter(
        RefreshToken.token_hash == token_hash,
        RefreshToken.user_id == current_user.id,
    ).first()
    if row and row.revoked_at is None:
        row.revoked_at = datetime.now(timezone.utc)
        record_audit(
            db,
            tenant_id=current_user.tenant_id,
            actor_user_id=current_user.id,
            action="user.logout",
            resource_type="user",
            resource_id=current_user.id,
        )
        db.commit()
    return MessageResponse(message="Logged out successfully")


@router.patch("/users/{user_id}/role", response_model=UserOut)
def update_user_role(
    user_id: str,
    payload: RoleUpdateRequest,
    admin_user: User = Depends(require_roles("admin")),
    db: Session = Depends(get_db),
) -> UserOut:
    """Admin-only role assignment within active tenant."""
    if payload.role_name not in ALLOWED_ROLES:
        raise HTTPException(status_code=422, detail="Unsupported role")
    target = db.query(User).filter(User.id == user_id, User.tenant_id == admin_user.tenant_id).first()
    if not target:
        raise HTTPException(status_code=404, detail="User not found in tenant")
    target.role_name = payload.role_name
    record_audit(
        db,
        tenant_id=admin_user.tenant_id,
        actor_user_id=admin_user.id,
        action="user.role_updated",
        resource_type="user",
        resource_id=target.id,
        details={"new_role": payload.role_name},
    )
    db.commit()
    db.refresh(target)
    return UserOut.model_validate(target)


@router.post("/api-keys", status_code=status.HTTP_201_CREATED)
def create_api_key(
    payload: ApiKeyCreateRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict:
    """Create a scoped partner/developer API key (plaintext returned once)."""
    raw_key = generate_api_key()
    row = ApiKey(
        tenant_id=current_user.tenant_id,
        user_id=current_user.id,
        name=payload.name,
        key_prefix=raw_key[:12],
        key_hash=hash_token(raw_key),
        scopes=payload.scopes,
    )
    db.add(row)
    db.commit()
    db.refresh(row)
    return {"api_key": raw_key, "metadata": ApiKeyOut.model_validate(row).model_dump()}


@router.get("/audit-logs", response_model=PaginatedResponse[AuditLogOut])
def list_audit_logs(
    current_user: User = Depends(require_roles("admin", "agronomist", "analyst")),
    paging: tuple[int, int] = Depends(pagination_params),
    db: Session = Depends(get_db),
) -> PaginatedResponse[AuditLogOut]:
    page, page_size = paging
    q = db.query(AuditLog).filter(AuditLog.tenant_id == current_user.tenant_id).order_by(AuditLog.created_at.desc())
    total = q.count()
    items = q.offset((page - 1) * page_size).limit(page_size).all()
    return PaginatedResponse(
        items=[AuditLogOut.model_validate(i) for i in items],
        total=total,
        page=page,
        page_size=page_size,
    )
