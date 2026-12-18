"""Common API request and response Pydantic schemas."""

from datetime import datetime
from typing import Literal

from pydantic import BaseModel, Field


class ServiceDependencyStatus(BaseModel):
    """Status of an optional or future backend dependency."""

    name: str = Field(..., min_length=1, max_length=64)
    status: Literal["connected", "not_configured", "degraded"]
    notes: str = Field(..., min_length=1, max_length=256)


class HealthResponse(BaseModel):
    """Response model for GET /api/v1/health."""

    status: Literal["healthy", "degraded"]
    service: str
    environment: str
    phase: str = "Phase 1 — Foundation"
    timestamp: datetime
    dependencies: list[ServiceDependencyStatus]


class VersionResponse(BaseModel):
    """Response model for GET /api/v1/version."""

    name: str
    version: str
    api_prefix: str = "/api/v1"
    environment: str
    python_version: str
    ai_provider: str
    phase: str = "Phase 1 — Foundation"


class ErrorDetail(BaseModel):
    """Structured field-level or contextual error item."""

    field: str | None = None
    message: str
    type: str | None = None


class ErrorPayload(BaseModel):
    """Error payload nested inside ErrorResponse."""

    code: str
    message: str
    details: list[ErrorDetail] = Field(default_factory=list)


class ErrorResponse(BaseModel):
    """Standardized error envelope for all failed API responses."""

    status: Literal["error"] = "error"
    error: ErrorPayload
    request_id: str | None = None
    timestamp: datetime
