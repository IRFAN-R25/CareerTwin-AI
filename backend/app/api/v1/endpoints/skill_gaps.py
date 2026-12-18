"""Versioned API endpoints for Phase 4 Intelligent Skill Gap Analysis."""

from typing import Annotated

from fastapi import APIRouter, Depends, Path, Query

from app.api.v1.dependencies_ai import get_ai_orchestrator
from app.api.v1.endpoints.assessments import (
    enforce_rate_limit,
    get_assessment_repository,
    require_client_id,
)
from app.api.v1.endpoints.careers import get_career_repository
from app.core.config import Settings, get_settings
from app.repositories.assessment_repository import AssessmentRepositoryPort
from app.repositories.career_repository import CareerRepositoryPort
from app.repositories.postgres_repositories import PostgresSkillGapRepository
from app.repositories.skill_gap_repository import (
    SkillGapRepositoryPort,
    SQLiteSkillGapRepository,
)
from app.schemas.skill_gaps import (
    CareerRequirementsResponse,
    SkillGapAnalysisResponse,
    SkillGapHistoryResponse,
    SkillGapPrioritiesResponse,
)
from app.services.ai_provider import AIOrchestrator, build_ai_provider
from app.services.skill_gap_service import SkillGapService

router = APIRouter(tags=["Skill Gap Analysis"])

CAREER_ID_PATTERN = r"^[a-z0-9_]{2,64}$"

_skill_gap_repository_cache: dict[str, SQLiteSkillGapRepository] = {}


def get_skill_gap_repository(
    settings: Annotated[Settings, Depends(get_settings)],
) -> SkillGapRepositoryPort:
    """Return active PostgreSQL (RLS) or SQLite skill gap repository."""
    if settings.postgres_configured:
        return PostgresSkillGapRepository(settings.database_url)
    repo = _skill_gap_repository_cache.get(settings.database_path)
    if repo is None:
        repo = SQLiteSkillGapRepository(settings.database_path)
        _skill_gap_repository_cache[settings.database_path] = repo
    return repo


def get_skill_gap_service(
    gap_repo: Annotated[SkillGapRepositoryPort, Depends(get_skill_gap_repository)],
    career_repo: Annotated[CareerRepositoryPort, Depends(get_career_repository)],
    assessment_repo: Annotated[AssessmentRepositoryPort, Depends(get_assessment_repository)],
    settings: Annotated[Settings, Depends(get_settings)],
    orchestrator: Annotated[AIOrchestrator, Depends(get_ai_orchestrator)],
) -> SkillGapService:
    """Construct SkillGapService wired with persistence and AIOrchestrator."""
    return SkillGapService(
        gap_repo=gap_repo,
        career_repo=career_repo,
        assessment_repo=assessment_repo,
        ai_provider=build_ai_provider(settings),
        orchestrator=orchestrator,
    )


@router.get(
    "/skill-gaps/history/list",
    response_model=SkillGapHistoryResponse,
    summary="List Skill Gap Analysis History",
    dependencies=[Depends(enforce_rate_limit)],
)
async def list_skill_gap_history(
    client_id: Annotated[str, Depends(require_client_id)],
    service: Annotated[SkillGapService, Depends(get_skill_gap_service)],
    career_id: Annotated[str | None, Query(pattern=CAREER_ID_PATTERN)] = None,
) -> SkillGapHistoryResponse:
    """Return chronological skill gap snapshots for the active workspace."""
    return service.get_history(client_id=client_id, career_id=career_id)


@router.get(
    "/skill-gaps/{career_id}",
    response_model=SkillGapAnalysisResponse,
    summary="Get Career-Specific Skill Gap Analysis",
    dependencies=[Depends(enforce_rate_limit)],
)
async def get_skill_gap_analysis(
    career_id: Annotated[str, Path(pattern=CAREER_ID_PATTERN)],
    client_id: Annotated[str, Depends(require_client_id)],
    service: Annotated[SkillGapService, Depends(get_skill_gap_service)],
) -> SkillGapAnalysisResponse:
    """Compute or retrieve synchronized skill gap analysis for a target career."""
    return await service.get_skill_gap_analysis(client_id=client_id, career_id=career_id)


@router.post(
    "/skill-gaps/{career_id}/refresh",
    response_model=SkillGapAnalysisResponse,
    summary="Recalculate Career Skill Gap Analysis",
    dependencies=[Depends(enforce_rate_limit)],
)
async def refresh_skill_gap_analysis(
    career_id: Annotated[str, Path(pattern=CAREER_ID_PATTERN)],
    client_id: Annotated[str, Depends(require_client_id)],
    service: Annotated[SkillGapService, Depends(get_skill_gap_service)],
) -> SkillGapAnalysisResponse:
    """Force recalculation and save a fresh skill gap snapshot."""
    return await service.recalculate_skill_gap(
        client_id=client_id,
        career_id=career_id,
        trigger_source="manual_refresh",
    )


@router.get(
    "/skill-gaps/{career_id}/requirements",
    response_model=CareerRequirementsResponse,
    summary="Get Career Skill Requirements & Prerequisites",
    dependencies=[Depends(enforce_rate_limit)],
)
async def get_career_skill_requirements(
    career_id: Annotated[str, Path(pattern=CAREER_ID_PATTERN)],
    service: Annotated[SkillGapService, Depends(get_skill_gap_service)],
) -> CareerRequirementsResponse:
    """Return weighted requirements, target proficiencies, tiers, and prerequisite links."""
    return service.get_career_requirements(career_id=career_id)


@router.get(
    "/skill-gaps/{career_id}/priorities",
    response_model=SkillGapPrioritiesResponse,
    summary="Get Ordered Learning Priorities & Phase 5 Handoff",
    dependencies=[Depends(enforce_rate_limit)],
)
async def get_learning_priorities(
    career_id: Annotated[str, Path(pattern=CAREER_ID_PATTERN)],
    client_id: Annotated[str, Depends(require_client_id)],
    service: Annotated[SkillGapService, Depends(get_skill_gap_service)],
) -> SkillGapPrioritiesResponse:
    """Return High/Medium/Low prioritized learning actions and Phase 5 roadmap handoff."""
    return await service.get_learning_priorities(client_id=client_id, career_id=career_id)
