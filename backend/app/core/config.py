"""Environment-based application configuration.

All secrets and environment-specific values come from environment variables (or a local
``.env`` file in development). Nothing sensitive is hard-coded.
"""

import json
from functools import lru_cache
from typing import Annotated, Literal

from pydantic import Field, field_validator
from pydantic_settings import BaseSettings, NoDecode, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    # --- Application -------------------------------------------------------------
    app_name: str = "ProfileFinder AI"
    environment: Literal["development", "test", "staging", "production"] = "development"
    debug: bool = False
    api_prefix: str = "/api/v1"
    frontend_url: str = "http://localhost:4200"
    # Comma-separated list (or JSON array). NoDecode stops pydantic-settings from forcing JSON.
    cors_origins: Annotated[list[str], NoDecode] = Field(default_factory=lambda: ["http://localhost:4200"])

    # --- Database / cache --------------------------------------------------------
    database_url: str = "postgresql+psycopg://profilefinder:profilefinder@localhost:5432/profilefinder"
    # Schema-owner connection used only by Alembic (falls back to DATABASE_URL).
    migration_database_url: str = ""
    redis_url: str = "redis://localhost:6379/0"

    # --- Security ----------------------------------------------------------------
    secret_key: str = Field(default="change-me-in-production-please-32b", min_length=32)
    # Fernet key (urlsafe base64, 32 bytes) used to encrypt OAuth tokens and MFA secrets.
    # In production this comes from AWS Secrets Manager / KMS via the environment.
    encryption_key: str = ""
    access_token_ttl_minutes: int = 15
    refresh_token_ttl_days: int = 14
    email_token_ttl_hours: int = 24
    password_reset_ttl_minutes: int = 30
    mfa_challenge_ttl_minutes: int = 5
    max_failed_logins: int = 5
    lockout_minutes: int = 15
    refresh_cookie_name: str = "pf_refresh"
    cookie_secure: bool = True

    # --- Consent -----------------------------------------------------------------
    consent_policy_version: str = "2026-12-01"
    consent_default_ttl_days: int = 90

    # --- Discovery ---------------------------------------------------------------
    discovery_fetch_timeout_seconds: float = 10.0
    discovery_fetch_max_bytes: int = 1_000_000
    # Jobs a user may have queued or running at the same time.
    discovery_max_active_jobs: int = 2
    # Per-job time limits (seconds). The hard limit kills the task; the soft one lets it finish cleanly.
    discovery_job_soft_time_limit: int = 600
    discovery_job_time_limit: int = 660
    # Queued jobs not picked up within this many seconds are dispatched again by the sweeper.
    discovery_requeue_after_seconds: int = 120

    # --- YouTube Data API v3 (API key, public channel data) ------------------------
    # Empty = YouTube lookup is not configured. Restrict the key to the YouTube Data API.
    youtube_api_key: str = ""
    youtube_api_timeout_seconds: float = 10.0

    # --- OAuth (connected accounts) ---------------------------------------------
    # Public base URL the provider redirects back to (``/api/v1/oauth/{platform}/callback`` is
    # appended). Defaults to FRONTEND_URL, which serves the API through its reverse proxy.
    oauth_redirect_base_url: str = ""
    # Google OAuth client (YouTube, read-only scope). Empty = connecting YouTube is not offered.
    google_client_id: str = ""
    google_client_secret: str = ""
    # LinkedIn "Sign In with LinkedIn using OpenID Connect" product.
    linkedin_client_id: str = ""
    linkedin_client_secret: str = ""

    # --- Background workers ------------------------------------------------------
    # Runs tasks in-process instead of via Redis. Tests only.
    celery_task_always_eager: bool = False

    # --- Storage -----------------------------------------------------------------
    storage_backend: Literal["local", "s3"] = "local"
    local_storage_path: str = "var/storage"
    s3_bucket: str = ""
    s3_kms_key_id: str = ""
    aws_region: str = "ap-south-1"

    # --- Email -------------------------------------------------------------------
    smtp_host: str = "localhost"
    smtp_port: int = 1025
    smtp_username: str = ""
    smtp_password: str = ""
    smtp_use_tls: bool = False
    email_from: str = "ProfileFinder AI <no-reply@profilefinder.local>"
    email_backend: Literal["smtp", "console", "memory"] = "console"

    # --- Billing ---------------------------------------------------------------
    plans_config_path: str = ""

    # --- Rate limiting -----------------------------------------------------------
    rate_limit_enabled: bool = True
    auth_rate_limit_per_minute: int = 10

    @field_validator("cors_origins", mode="before")
    @classmethod
    def _split_origins(cls, value: object) -> object:
        if isinstance(value, str):
            value = value.strip()
            if value.startswith("["):
                return json.loads(value)
            return [v.strip() for v in value.split(",") if v.strip()]
        return value

    @property
    def is_production(self) -> bool:
        return self.environment == "production"


@lru_cache
def get_settings() -> Settings:
    settings = Settings()
    if settings.is_production and settings.secret_key.startswith("change-me"):
        raise RuntimeError("SECRET_KEY must be set in production")
    if settings.is_production and not settings.encryption_key:
        raise RuntimeError("ENCRYPTION_KEY must be set in production")
    return settings
