"""Health and version inspection endpoints for API v1."""

import platform
from datetime import UTC, datetime
from typing import Annotated

from fastapi import APIRouter, Depends, Query

from app.api.v1.endpoints.assessments import get_assessment_repository
from app.core.config import Settings, get_settings
from app.repositories.assessment_repository import AssessmentRepositoryPort
from app.schemas.common import HealthResponse, ServiceDependencyStatus, VersionResponse
from app.services.ai_provider import AIProviderPort, build_ai_provider
from app.services.database import (
    DatabasePort,
    PostgresDatabaseAdapter,
    SQLiteDatabaseAdapter,
)

router = APIRouter(tags=["System"])


def get_ai_provider(
    settings: Annotated[Settings, Depends(get_settings)],
) -> AIProviderPort:
    """Dependency returning active AI provider adapter."""
    return build_ai_provider(settings)


def get_database_port(
    repo: Annotated[AssessmentRepositoryPort, Depends(get_assessment_repository)],
    settings: Annotated[Settings, Depends(get_settings)],
) -> DatabasePort:
    """Dependency returning active database persistence adapter."""
    if settings.postgres_configured:
        return PostgresDatabaseAdapter(repo)
    return SQLiteDatabaseAdapter(repo)


@router.get(
    "/health",
    response_model=HealthResponse,
    summary="Service Health Check",
    description="Returns live API status and integration readiness for Phase 8.",
)
async def health_check(
    settings: Annotated[Settings, Depends(get_settings)],
    ai_provider: Annotated[AIProviderPort, Depends(get_ai_provider)],
    database: Annotated[DatabasePort, Depends(get_database_port)],
    include_details: Annotated[
        bool,
        Query(description="Include non-sensitive dependency readiness details."),
    ] = True,
) -> HealthResponse:
    """Report backend service health without exposing secrets or PII."""
    dependencies: list[ServiceDependencyStatus] = []
    if include_details:
        ai_ready = await ai_provider.is_ready()
        db_ready = await database.health_check()
        dependencies = [
            ServiceDependencyStatus(
                name="sqlite_local_persistence",
                status=(
                    "connected"
                    if (not settings.postgres_configured and db_ready)
                    else "not_configured"
                ),
                notes=(
                    "Local SQLite repository active for isolated development."
                    if not settings.postgres_configured
                    else "Primary persistence switched to PostgreSQL."
                ),
            ),
            ServiceDependencyStatus(
                name="supabase_postgresql",
                status=(
                    "connected"
                    if (settings.postgres_configured and db_ready)
                    else "not_configured"
                ),
                notes=(
                    "Supabase PostgreSQL + RLS active."
                    if settings.postgres_configured
                    else (
                        "Migration 0002 prepared; set DATABASE_URL to enable cloud PostgreSQL."
                    )
                ),
            ),
            ServiceDependencyStatus(
                name="supabase_auth",
                status="connected" if settings.supabase_configured else "not_configured",
                notes=(
                    "Supabase JWKS asymmetric JWT verification active."
                    if settings.supabase_configured
                    else "Isolated local RSA-JWKS test auth active in development/test."
                ),
            ),
            ServiceDependencyStatus(
                name="ai_intelligence_engine",
                status="connected" if ai_ready else "not_configured",
                notes=(
                    f"Optional {ai_provider.provider_name} adapter connected."
                    if ai_ready
                    else "Rule-based assessment & recommendation engines active; LLM unset."
                ),
            ),
        ]

    return HealthResponse(
        status="healthy",
        service=settings.app_name,
        environment=settings.app_env,
        phase="Phase 8 — Advanced AI Intelligence & Personalized Career Mentor",
        timestamp=datetime.now(UTC),
        dependencies=dependencies,
    )


@router.get(
    "/version",
    response_model=VersionResponse,
    summary="API Version Metadata",
    description="Returns semantic version and runtime metadata.",
)
async def get_version(
    settings: Annotated[Settings, Depends(get_settings)],
    ai_provider: Annotated[AIProviderPort, Depends(get_ai_provider)],
) -> VersionResponse:
    """Return non-sensitive build and API version metadata."""
    return VersionResponse(
        name=settings.app_name,
        version=settings.app_version,
        environment=settings.app_env,
        python_version=platform.python_version(),
        ai_provider=ai_provider.provider_name,
        phase="Phase 8 — Advanced AI Intelligence & Personalized Career Mentor",
    )
