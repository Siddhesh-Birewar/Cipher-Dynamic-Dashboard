from functools import lru_cache
from pathlib import Path
from typing import Annotated, Literal

from pydantic import Field, field_validator, model_validator
from pydantic_settings import BaseSettings, NoDecode, SettingsConfigDict

REPO_ROOT = Path(__file__).resolve().parents[3]


class Settings(BaseSettings):
    """Validated application settings for CIPHER backend."""

    model_config = SettingsConfigDict(
        env_prefix="CIPHER_",
        env_file=str(REPO_ROOT / ".env"),
        env_file_encoding="utf-8",
        extra="ignore",
        case_sensitive=False,
    )

    app_name: str = "CIPHER Grievance Intelligence API"
    app_version: str = "0.1.0"
    env: Literal["development", "test", "staging", "production"] = "development"
    host: str = "127.0.0.1"
    port: int = Field(default=8000, ge=1, le=65535)
    log_level: Literal["DEBUG", "INFO", "WARNING", "ERROR", "CRITICAL"] = "INFO"

    database_url: str = (
        "postgresql+psycopg://cipher_dev:cipher_dev_local_only@127.0.0.1:5432/cipher_dev"
    )
    allowed_origins: Annotated[list[str], NoDecode] = Field(
        default_factory=lambda: [
            "http://127.0.0.1:5173",
            "http://localhost:5173",
            "http://127.0.0.1:4173",
            "http://localhost:4173",
        ]
    )
    shared_configs_dir: Path = REPO_ROOT / "shared" / "configs"

    auth_mode: Literal["development", "production", "disabled"] = "development"
    persistence_mode: Literal["auto", "postgres", "memory"] = "auto"
    seed_demo_on_startup: bool = True
    external_ai_enabled: bool = False
    session_ttl_seconds: int = Field(default=3600, ge=60, le=86400)
    session_cookie_name: str = "cipher_dev_session"
    csrf_cookie_name: str = "cipher_csrf_token"

    @model_validator(mode="after")
    def validate_auth_mode_security(self) -> "Settings":
        if self.env in {"staging", "production"} and self.auth_mode == "development":
            raise ValueError(
                "CIPHER_AUTH_MODE=development is strictly prohibited in staging/production."
            )
        return self

    @property
    def dev_auth_enabled(self) -> bool:
        """True only when explicitly running development auth in development/test."""
        return self.env in {"development", "test"} and self.auth_mode == "development"

    @field_validator("database_url")
    @classmethod
    def validate_postgres_url(cls, value: str) -> str:
        normalized = value.strip()
        if not normalized.startswith(("postgresql://", "postgresql+psycopg://")):
            raise ValueError(
                "CIPHER_DATABASE_URL must use PostgreSQL (postgresql:// or "
                "postgresql+psycopg://); SQLite fallback is prohibited."
            )
        return normalized

    @field_validator("allowed_origins", mode="before")
    @classmethod
    def parse_allowed_origins(cls, value: object) -> list[str]:
        if isinstance(value, str):
            origins = [item.strip() for item in value.split(",") if item.strip()]
        elif isinstance(value, list):
            origins = [str(item).strip() for item in value if str(item).strip()]
        else:
            raise ValueError(
                "CIPHER_ALLOWED_ORIGINS must be a comma-separated string or list."
            )

        if "*" in origins:
            raise ValueError("Wildcard '*' CORS origin is prohibited.")
        return origins


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    """Return cached validated Settings instance."""
    return Settings()
