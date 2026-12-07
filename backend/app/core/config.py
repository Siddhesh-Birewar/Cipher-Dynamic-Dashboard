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
    external_ocr_authorized: bool = False

    evidence_storage_dir: Path = REPO_ROOT / "evidence"
    max_evidence_upload_bytes: int = Field(
        default=10 * 1024 * 1024, ge=1024, le=100 * 1024 * 1024
    )
    malware_scanner_mode: Literal["auto", "clamav", "unavailable"] = "auto"
    clamav_host: str = "127.0.0.1"
    clamav_port: int = Field(default=3310, ge=1, le=65535)
    clamav_timeout_seconds: float = Field(default=15.0, ge=1.0, le=120.0)
    clamav_max_scan_bytes: int = Field(default=10 * 1024 * 1024, ge=1024, le=100 * 1024 * 1024)

    ocr_mode: Literal["auto", "local", "unavailable"] = "auto"
    ollama_base_url: str = "http://127.0.0.1:11434"
    ollama_ocr_model: str = "glm-ocr:latest"
    ollama_ocr_fallback_model: str | None = "mosaic-glm-ocr:native-bf16-10-9-3"
    ocr_timeout_seconds: float = Field(default=45.0, ge=2.0, le=180.0)
    ocr_max_pages: int = Field(default=5, ge=1, le=20)
    ocr_max_image_pixels: int = Field(default=16_000_000, ge=10_000, le=64_000_000)
    ocr_max_render_dim: int = Field(default=1600, ge=256, le=4096)
    ocr_max_output_chars: int = Field(default=24_000, ge=500, le=200_000)
    ocr_max_concurrent_jobs: int = Field(default=2, ge=1, le=8)

    location_default_radius_meters: int = Field(default=5000, ge=500, le=25_000)
    location_min_radius_meters: int = Field(default=500, ge=100, le=5000)
    location_max_radius_meters: int = Field(default=25_000, ge=1000, le=50_000)
    location_default_time_window_days: int = Field(default=30, ge=1, le=365)
    location_max_time_window_days: int = Field(default=365, ge=7, le=1825)
    location_recurrence_min_count: int = Field(default=3, ge=2, le=25)
    external_geocoding_enabled: bool = False
    external_map_tiles_enabled: bool = False

    resolution_prediction_enabled: bool = True
    resolution_prediction_bundle_dir: Path = (
        REPO_ROOT
        / "ml"
        / "artifacts"
        / "resolution_prediction"
        / "v2_1"
        / "t12_runtime_bundle"
    )
    resolution_prediction_allowed_root: Path = (
        REPO_ROOT / "ml" / "artifacts" / "resolution_prediction" / "v2_1"
    )
    resolution_prediction_trusted_release_path: Path = (
        REPO_ROOT
        / "ml"
        / "artifacts"
        / "resolution_prediction"
        / "v2_1"
        / "t13_release"
        / "trusted_release_v2_1_t13.json"
    )
    resolution_prediction_release_pin_path: Path = (
        REPO_ROOT / "scripts" / "resolution_prediction_release_pin.json"
    )
    resolution_prediction_expected_release_sha256: str | None = None
    resolution_prediction_timeout_seconds: float = Field(default=2.0, ge=0.1, le=30.0)
    research_preview_enabled: bool = False
    research_preview_hmac_secret: str | None = Field(default=None, repr=False)

    comm_external_delivery_enabled: bool = False
    comm_provider_mode: Literal["disabled", "local_test"] = "disabled"
    comm_max_delivery_retries: int = Field(default=3, ge=1, le=10)
    comm_webhook_hmac_secret: str | None = Field(default=None, repr=False)
    comm_citizen_portal_hmac_secret: str | None = Field(default=None, repr=False)

    session_ttl_seconds: int = Field(default=3600, ge=60, le=86400)
    session_cookie_name: str = "cipher_dev_session"
    csrf_cookie_name: str = "cipher_csrf_token"

    @model_validator(mode="after")
    def validate_auth_mode_security(self) -> "Settings":
        if self.env in {"staging", "production"} and self.auth_mode == "development":
            raise ValueError(
                "CIPHER_AUTH_MODE=development is strictly prohibited in staging/production."
            )
        if self.env in {"staging", "production"} and self.research_preview_enabled:
            raise ValueError(
                "CIPHER_RESEARCH_PREVIEW_ENABLED is strictly prohibited in staging/production."
            )
        if self.env in {"staging", "production"} and self.comm_provider_mode == "local_test":
            raise ValueError(
                "CIPHER_COMM_PROVIDER_MODE=local_test is strictly prohibited in "
                "staging/production."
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
