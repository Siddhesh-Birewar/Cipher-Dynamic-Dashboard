from datetime import datetime
from typing import Literal

from pydantic import BaseModel, Field


class LivenessResponse(BaseModel):
    """Liveness probe indicating the FastAPI process is running."""

    status: Literal["ok"]
    service: str
    timestamp: datetime


class DependencyHealth(BaseModel):
    """Sanitized status of an internal runtime dependency."""

    status: Literal["ok", "unavailable"]
    detail: str


class ReadinessResponse(BaseModel):
    """Readiness probe verifying database and frozen configuration availability."""

    status: Literal["ready", "not_ready"]
    dependencies: dict[str, DependencyHealth]
    timestamp: datetime


class SystemInfoResponse(BaseModel):
    """Public-safe system foundation metadata (zero secrets, paths, or DSNs)."""

    service: str
    version: str
    environment: str
    api_prefix: str
    taxonomy_version: str
    domain_count: int
    workspace_config_count: int
    widget_count: int
    implemented_endpoints: list[str] = Field(default_factory=list)
    compatibility_notes: list[str] = Field(default_factory=list)
    timestamp: datetime
