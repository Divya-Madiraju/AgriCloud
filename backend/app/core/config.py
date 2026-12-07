"""Centralized application settings loaded from environment variables."""

from __future__ import annotations

from functools import lru_cache
from typing import List

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Enterprise configuration for AgriCloud API and worker services."""

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=False,
        extra="ignore",
    )

    app_name: str = "AI-Powered Agriculture Intelligence Cloud"
    app_version: str = "1.0.0"
    environment: str = Field(default="development", alias="AGRICLOUD_ENV")
    debug: bool = Field(default=False, alias="AGRICLOUD_DEBUG")
    api_v1_prefix: str = "/api/v1"

    # Database (defaults to local SQLite for zero-friction dev/CI; PostgreSQL+PostGIS in Docker/Prod)
    database_url: str = Field(
        default="sqlite:///./agricloud.db",
        alias="DATABASE_URL",
    )
    sql_echo: bool = False

    # Security & JWT
    secret_key: str = Field(
        default="dev-only-change-in-production-agricloud-jwt-secret-key-2026",
        alias="SECRET_KEY",
    )
    jwt_algorithm: str = "HS256"
    access_token_expire_minutes: int = 30
    refresh_token_expire_days: int = 7

    # CORS & Allowed Hosts
    cors_origins: List[str] = [
        "http://localhost:5173",
        "http://127.0.0.1:5173",
        "http://localhost:3000",
        "http://127.0.0.1:3000",
    ]

    # Rate Limiting
    rate_limit_requests: int = 240
    rate_limit_window_seconds: int = 60

    # Storage & Artifacts
    upload_dir: str = "./data/uploads"
    model_artifact_dir: str = "./data/models"
    max_upload_bytes: int = 10 * 1024 * 1024  # 10 MB

    # External Configurable Integrations
    redis_url: str = Field(default="redis://localhost:6379/0", alias="REDIS_URL")
    weather_api_provider: str = Field(default="open-meteo", alias="WEATHER_API_PROVIDER")
    weather_api_key: str = Field(default="", alias="WEATHER_API_KEY")
    satellite_provider: str = Field(default="sentinel-hub", alias="SATELLITE_PROVIDER")
    satellite_api_key: str = Field(default="", alias="SATELLITE_API_KEY")


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    """Return cached singleton Settings instance."""
    return Settings()
