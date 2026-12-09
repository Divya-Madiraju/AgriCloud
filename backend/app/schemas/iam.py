"""IAM Authentication, User, Role, and Audit Log schemas."""

from __future__ import annotations

from datetime import datetime
from typing import Any, Dict, List, Optional

from pydantic import BaseModel, EmailStr, Field

from backend.app.schemas.common import OrmBase

ALLOWED_ROLES = {
    "admin",
    "farmer",
    "agronomist",
    "researcher",
    "supplier",
    "business",
    "gov_official",
    "analyst",
}

PUBLIC_REGISTER_ROLES = {
    "farmer",
    "agronomist",
    "supplier",
    "business",
    "analyst",
}

PRIVILEGED_ROLES = ALLOWED_ROLES - PUBLIC_REGISTER_ROLES


class RegisterRequest(BaseModel):
    email: EmailStr
    password: str = Field(min_length=8, max_length=128)
    full_name: str = Field(min_length=2, max_length=150)
    tenant_name: str = Field(default="Default Agri Org", min_length=2, max_length=150)
    role_name: str = Field(default="farmer")
    region: str = Field(default="global", max_length=80)
    language: str = Field(default="en", max_length=16)


class LoginRequest(BaseModel):
    email: EmailStr
    password: str


class RefreshTokenRequest(BaseModel):
    refresh_token: str


class TokenPairResponse(BaseModel):
    access_token: str
    refresh_token: str
    token_type: str = "bearer"
    expires_in: int


class UserOut(OrmBase):
    id: str
    tenant_id: str
    email: EmailStr
    full_name: str
    role_name: str
    region: str
    language: str
    is_active: bool
    created_at: datetime


class AuthResponse(BaseModel):
    user: UserOut
    tokens: TokenPairResponse


class RoleUpdateRequest(BaseModel):
    role_name: str


class AuditLogOut(OrmBase):
    id: str
    tenant_id: str
    actor_user_id: Optional[str]
    action: str
    resource_type: str
    resource_id: Optional[str]
    details: Dict[str, Any]
    created_at: datetime


class ApiKeyCreateRequest(BaseModel):
    name: str = Field(min_length=2, max_length=120)
    scopes: List[str] = Field(default_factory=lambda: ["read"])


class ApiKeyOut(OrmBase):
    id: str
    name: str
    key_prefix: str
    scopes: List[str]
    is_active: bool
    created_at: datetime
