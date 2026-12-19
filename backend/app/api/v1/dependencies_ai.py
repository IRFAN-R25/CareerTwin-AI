"""Shared FastAPI dependencies for Phase 8 AI orchestration and telemetry."""

from typing import Annotated

from fastapi import Depends

from app.core.config import Settings, get_settings
from app.core.rate_limit import SlidingWindowRateLimiter
from app.repositories.ai_repository import AIRepositoryPort, SQLiteAIRepository
from app.repositories.postgres_repositories import PostgresAIRepository
from app.services.ai_provider import (
    AIOrchestrator,
    CircuitBreakerState,
    ProjectQuotaTracker,
    build_ai_provider,
)

_ai_repository_cache: dict[str, SQLiteAIRepository] = {}
_ai_breaker_cache: dict[str, CircuitBreakerState] = {}
_ai_rate_limiter_cache: dict[str, SlidingWindowRateLimiter] = {}
_ai_project_quota_cache: dict[str, ProjectQuotaTracker] = {}


def get_ai_repository(
    settings: Annotated[Settings, Depends(get_settings)],
) -> AIRepositoryPort:
    """Return active PostgreSQL (RLS) or SQLite AI telemetry and Mentor repository."""
    if settings.postgres_configured:
        return PostgresAIRepository(settings.database_url)
    repo = _ai_repository_cache.get(settings.database_path)
    if repo is None:
        repo = SQLiteAIRepository(settings.database_path)
        _ai_repository_cache[settings.database_path] = repo
    return repo


def get_ai_orchestrator(
    settings: Annotated[Settings, Depends(get_settings)],
    ai_repo: Annotated[AIRepositoryPort, Depends(get_ai_repository)],
) -> AIOrchestrator:
    """Construct provider-independent AIOrchestrator with shared breaker and rate limiter."""
    provider_key = f"{settings.effective_ai_provider}:{settings.effective_ai_model}"
    breaker = _ai_breaker_cache.get(provider_key)
    if breaker is None:
        breaker = CircuitBreakerState()
        _ai_breaker_cache[provider_key] = breaker

    limiter = _ai_rate_limiter_cache.get(settings.database_path)
    if limiter is None:
        limiter = SlidingWindowRateLimiter(
            max_requests=settings.ai_rate_limit_per_minute,
            window_seconds=60,
        )
        _ai_rate_limiter_cache[settings.database_path] = limiter

    project_quota = _ai_project_quota_cache.get(provider_key)
    if project_quota is None:
        project_quota = ProjectQuotaTracker(
            rpm_limit=settings.ai_project_rpm_limit,
            tpm_limit=settings.ai_project_tpm_limit,
            rpd_limit=settings.ai_project_rpd_limit,
        )
        _ai_project_quota_cache[provider_key] = project_quota

    return AIOrchestrator(
        provider=build_ai_provider(settings),
        settings=settings,
        ai_repo=ai_repo,
        circuit_breaker=breaker,
        rate_limiter=limiter,
        project_quota=project_quota,
    )
