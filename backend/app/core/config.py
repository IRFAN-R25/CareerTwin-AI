"""Environment-based application configuration."""

from functools import lru_cache
from typing import Literal

from pydantic import Field, field_validator, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Typed application settings loaded from environment variables."""

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=False,
        extra="ignore",
    )

    app_name: str = Field(default="CareerTwin AI API", min_length=1, max_length=100)
    app_version: str = Field(default="0.10.1", pattern=r"^\d+\.\d+\.\d+(-[a-zA-Z0-9.]+)?$")
    app_env: Literal["development", "staging", "production", "test"] = "development"
    debug: bool = False

    host: str = Field(default="127.0.0.1", min_length=1)
    port: int = Field(default=8000, ge=1, le=65535)

    cors_origins: str = Field(
        default="http://localhost:5173,http://127.0.0.1:5173",
        description="Comma-separated list of explicit allowed CORS origins.",
    )

    log_level: Literal["DEBUG", "INFO", "WARNING", "ERROR", "CRITICAL"] = "INFO"
    log_format: Literal["json", "text"] = "json"

    # Local SQLite persistence & PostgreSQL cloud database URL (when configured)
    database_path: str = Field(default="data/careertwin_dev.db", min_length=1)
    database_url: str = Field(default="", repr=False)
    database_pool_size: int = Field(default=5, ge=1, le=50)
    rate_limit_per_minute: int = Field(default=120, ge=10, le=10000)
    auth_rate_limit_per_minute: int = Field(default=30, ge=5, le=1000)

    # Provider-agnostic server-side AI configuration (never exposed to frontend)
    ai_provider: Literal["none", "mock", "openai", "gemini", "openai_compatible", "local"] = "none"
    ai_model: str = Field(default="", max_length=120)
    ai_api_key: str = Field(default="", repr=False)
    gemini_api_key: str = Field(default="", repr=False)
    gemini_model: str = Field(default="", max_length=120)
    ai_base_url: str = Field(default="", max_length=300)
    ai_timeout_seconds: float = Field(default=12.0, ge=1.0, le=60.0)
    ai_max_input_tokens: int = Field(default=2200, ge=256, le=32000)
    ai_max_output_tokens: int = Field(default=700, ge=100, le=4096)
    ai_retry_limit: int = Field(default=2, ge=0, le=5)
    ai_rate_limit_per_minute: int = Field(default=15, ge=1, le=1000)
    ai_daily_user_limit: int = Field(default=60, ge=1, le=10000)
    ai_project_rpm_limit: int = Field(default=15, ge=1, le=1000)
    ai_project_tpm_limit: int = Field(default=250_000, ge=1000, le=10_000_000)
    ai_project_rpd_limit: int = Field(default=500, ge=1, le=100_000)
    ai_max_concurrent_requests: int = Field(default=3, ge=1, le=50)
    ai_fallback_to_mock: bool = False
    ai_input_cost_per_1k: float = Field(default=0.0, ge=0.0)
    ai_output_cost_per_1k: float = Field(default=0.0, ge=0.0)

    # Feature-specific AI enablement switches
    ai_enable_career_insights: bool = True
    ai_enable_skill_gaps: bool = True
    ai_enable_roadmap: bool = True
    ai_enable_interview: bool = True
    ai_enable_resume: bool = True
    ai_enable_mentor: bool = True

    # Supabase Auth & PostgreSQL configuration (publishable/secret or anon/service_role)
    auth_mode: Literal["auto", "supabase", "isolated_test", "legacy_anonymous"] = "auto"
    supabase_url: str = Field(default="", max_length=300)
    supabase_publishable_key: str = Field(default="", repr=False)
    supabase_anon_key: str = Field(default="", repr=False)
    supabase_secret_key: str = Field(default="", repr=False)
    supabase_service_role_key: str = Field(default="", repr=False)
    supabase_jwks_url: str = Field(default="", max_length=400)
    supabase_jwt_issuer: str = Field(default="", max_length=300)
    supabase_jwt_audience: str = Field(default="authenticated", max_length=120)

    @field_validator("cors_origins")
    @classmethod
    def validate_cors_origins(cls, value: str) -> str:
        """Disallow wildcard origins to enforce explicit CORS allowlists."""
        origins = [item.strip() for item in value.split(",") if item.strip()]
        if not origins:
            raise ValueError("CORS_ORIGINS must specify at least one explicit origin.")
        if "*" in origins:
            raise ValueError("Wildcard '*' is not permitted in CORS_ORIGINS.")
        return ",".join(origins)

    @model_validator(mode="after")
    def validate_security_mode(self) -> "Settings":
        """Enforce fail-closed production and staging security boundaries."""
        if self.auth_mode == "legacy_anonymous" and self.app_env != "test":
            raise ValueError("legacy_anonymous auth_mode is restricted strictly to test runs.")
        if self.app_env in ("staging", "production"):
            if self.debug:
                raise ValueError("DEBUG must be false in staging and production environments.")
            if self.effective_auth_mode != "supabase":
                raise ValueError(
                    "Staging and production environments require Supabase authentication."
                )
            if not self.supabase_url.strip().lower().startswith("https://"):
                raise ValueError("Staging and production SUPABASE_URL must use HTTPS.")
        if self.app_env == "production" and not self.postgres_configured:
            raise ValueError("Production environment requires PostgreSQL DATABASE_URL.")
        return self

    @property
    def cors_origin_list(self) -> list[str]:
        """Return parsed explicit CORS origin list."""
        return [origin.strip() for origin in self.cors_origins.split(",") if origin.strip()]

    @property
    def supabase_configured(self) -> bool:
        """Whether Supabase project URL is configured."""
        return bool(self.supabase_url.strip())

    @property
    def postgres_configured(self) -> bool:
        """Whether PostgreSQL DATABASE_URL is configured."""
        return bool(self.database_url.strip())

    @property
    def effective_supabase_public_key(self) -> str:
        """Return publishable or legacy anon key."""
        return (self.supabase_publishable_key or self.supabase_anon_key).strip()

    @property
    def effective_supabase_secret_key(self) -> str:
        """Return secret (sb_secret_...) or legacy service_role key."""
        return (self.supabase_secret_key or self.supabase_service_role_key).strip()

    @property
    def effective_auth_mode(self) -> Literal["supabase", "isolated_test", "legacy_anonymous"]:
        """Resolve runtime authentication mode."""
        if self.auth_mode != "auto":
            return self.auth_mode
        return "supabase" if self.supabase_configured else "isolated_test"

    @property
    def resolved_jwks_url(self) -> str:
        """Resolve JWKS endpoint URL for Supabase verification."""
        if self.supabase_jwks_url.strip():
            return self.supabase_jwks_url.strip()
        base = self.supabase_url.strip().rstrip("/")
        return f"{base}/auth/v1/.well-known/jwks.json" if base else ""

    @property
    def resolved_jwt_issuer(self) -> str:
        """Resolve expected JWT issuer claim."""
        if self.supabase_jwt_issuer.strip():
            return self.supabase_jwt_issuer.strip()
        base = self.supabase_url.strip().rstrip("/")
        return f"{base}/auth/v1" if base else "careertwin-isolated-test-auth"

    @property
    def effective_ai_api_key(self) -> str:
        """Resolve server-side provider API key without exposing secrets."""
        if self.ai_provider == "gemini":
            return (self.gemini_api_key or self.ai_api_key).strip()
        return self.ai_api_key.strip()

    @property
    def effective_ai_model(self) -> str:
        """Resolve active model identifier for the configured provider."""
        if self.ai_provider == "gemini":
            if self.gemini_model.strip():
                return self.gemini_model.strip()
            legacy = self.ai_model.strip()
            if legacy and "mock" not in legacy.lower():
                return legacy
            return "gemini-3.5-flash-lite"
        if self.ai_provider == "mock":
            return (self.ai_model or "careertwin-simulated-mock-v1").strip()
        return self.ai_model.strip()

    @property
    def effective_ai_provider(self) -> Literal["none", "mock", "openai", "gemini"]:
        """Normalize provider configuration safely."""
        if self.ai_provider in ("openai", "openai_compatible"):
            return "openai" if self.effective_ai_api_key else "none"
        if self.ai_provider == "gemini":
            return "gemini" if self.effective_ai_api_key else "none"
        if self.ai_provider == "mock":
            return "mock"
        return "none"


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    """Return cached application settings instance."""
    return Settings()
