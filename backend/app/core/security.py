"""Security primitives: password hashing, JWT tokens, refresh rotation, and upload sanitization."""

from __future__ import annotations

import hashlib
import secrets
import threading
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any, Dict, Optional
from uuid import uuid4

import bcrypt
from jose import JWTError, jwt

from backend.app.core.config import get_settings

_REVOKED_JTIS: Dict[str, float] = {}
_REVOKED_LOCK = threading.Lock()


def revoke_access_jti(jti: str, exp_ts: Optional[int] = None) -> None:
    """Record a JWT access token JTI in the active revocation denylist."""
    if not jti:
        return
    now_ts = datetime.now(timezone.utc).timestamp()
    with _REVOKED_LOCK:
        # Prune expired entries opportunistically
        expired = [k for k, v in _REVOKED_JTIS.items() if v < now_ts]
        for k in expired:
            _REVOKED_JTIS.pop(k, None)
        _REVOKED_JTIS[jti] = float(exp_ts or (now_ts + 3600))


def is_jti_revoked(jti: str) -> bool:
    """Return True if an access token JTI has been explicitly revoked."""
    if not jti:
        return False
    with _REVOKED_LOCK:
        exp = _REVOKED_JTIS.get(jti)
        if exp is None:
            return False
        if exp < datetime.now(timezone.utc).timestamp():
            _REVOKED_JTIS.pop(jti, None)
            return False
        return True


def _normalize_password(password: str) -> bytes:
    """Pre-hash long passwords with SHA-256 hex digest to avoid bcrypt 72-byte truncation."""
    return hashlib.sha256(password.encode("utf-8")).hexdigest().encode("ascii")


def hash_password(password: str) -> str:
    """Hash a plaintext password using bcrypt with per-password random salt."""
    salt = bcrypt.gensalt(rounds=12)
    hashed = bcrypt.hashpw(_normalize_password(password), salt)
    return hashed.decode("ascii")


def verify_password(plain_password: str, hashed_password: str) -> bool:
    """Verify a plaintext password against a stored bcrypt hash."""
    try:
        return bcrypt.checkpw(_normalize_password(plain_password), hashed_password.encode("ascii"))
    except ValueError:
        return False


def hash_token(raw_token: str) -> str:
    """Compute deterministic SHA-256 digest for storing refresh/API tokens."""
    return hashlib.sha256(raw_token.encode("utf-8")).hexdigest()


def create_access_token(
    subject: str,
    tenant_id: str,
    role: str,
    expires_delta: Optional[timedelta] = None,
    extra_claims: Optional[Dict[str, Any]] = None,
) -> str:
    """Create signed short-lived JWT access token."""
    settings = get_settings()
    now = datetime.now(timezone.utc)
    expire = now + (expires_delta or timedelta(minutes=settings.access_token_expire_minutes))
    payload: Dict[str, Any] = {
        "sub": subject,
        "tenant_id": tenant_id,
        "role": role,
        "type": "access",
        "jti": str(uuid4()),
        "iat": int(now.timestamp()),
        "exp": int(expire.timestamp()),
    }
    if extra_claims:
        payload.update(extra_claims)
    return jwt.encode(payload, settings.secret_key, algorithm=settings.jwt_algorithm)


def create_refresh_token(subject: str, tenant_id: str, family_id: Optional[str] = None) -> Dict[str, Any]:
    """Create signed refresh token and metadata for server-side rotation tracking."""
    settings = get_settings()
    now = datetime.now(timezone.utc)
    expire = now + timedelta(days=settings.refresh_token_expire_days)
    jti = str(uuid4())
    fam = family_id or str(uuid4())
    payload = {
        "sub": subject,
        "tenant_id": tenant_id,
        "type": "refresh",
        "jti": jti,
        "family_id": fam,
        "iat": int(now.timestamp()),
        "exp": int(expire.timestamp()),
    }
    token = jwt.encode(payload, settings.secret_key, algorithm=settings.jwt_algorithm)
    return {
        "token": token,
        "jti": jti,
        "family_id": fam,
        "token_hash": hash_token(token),
        "expires_at": expire,
    }


def decode_token(token: str) -> Dict[str, Any]:
    """Decode and validate a JWT token signature and expiration."""
    settings = get_settings()
    try:
        return jwt.decode(token, settings.secret_key, algorithms=[settings.jwt_algorithm])
    except JWTError as exc:
        raise ValueError(f"Invalid or expired token: {exc}") from exc


def mint_oidc_id_token(
    email: str,
    full_name: str = "OIDC Enterprise User",
    role: str = "analyst",
    tenant_slug: Optional[str] = None,
) -> str:
    """Create a signed OIDC ID assertion token (used for enterprise SSO testing/federation)."""
    settings = get_settings()
    now = datetime.now(timezone.utc)
    payload: Dict[str, Any] = {
        "iss": settings.oidc_issuer,
        "aud": settings.oidc_client_id,
        "sub": f"oidc|{email.lower()}",
        "email": email.lower(),
        "name": full_name,
        "role": role,
        "email_verified": True,
        "iat": int(now.timestamp()),
        "exp": int((now + timedelta(minutes=10)).timestamp()),
    }
    if tenant_slug:
        payload["tenant_slug"] = tenant_slug
    return jwt.encode(payload, settings.oidc_shared_secret, algorithm="HS256")


def verify_oidc_id_token(id_token: str) -> Dict[str, Any]:
    """Validate an OIDC ID assertion token against configured issuer, audience, and signature."""
    settings = get_settings()
    try:
        claims = jwt.decode(
            id_token,
            settings.oidc_shared_secret,
            algorithms=["HS256"],
            audience=settings.oidc_client_id,
            issuer=settings.oidc_issuer,
        )
    except JWTError as exc:
        raise ValueError(f"Invalid OIDC ID token: {exc}") from exc
    if not claims.get("email"):
        raise ValueError("OIDC ID token missing 'email' claim")
    return claims


def generate_api_key() -> str:
    """Generate a high-entropy API key with recognizable prefix."""
    return f"agri_{secrets.token_urlsafe(32)}"


def sanitize_filename(filename: str) -> str:
    """Strip path traversal components and non-safe characters from uploaded filenames."""
    base = Path(filename).name
    safe = "".join(ch if ch.isalnum() or ch in {".", "-", "_"} else "_" for ch in base)
    return safe or f"upload_{uuid4().hex[:8]}"
