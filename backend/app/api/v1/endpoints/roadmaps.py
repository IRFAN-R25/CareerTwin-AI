"""Versioned API endpoints for Phase 5 Adaptive Learning Roadmaps."""

from typing import Annotated

from fastapi import APIRouter, Depends, Path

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
from app.repositories.postgres_repositories import PostgresRoadmapRepository
from app.repositories.roadmap_repository import (
    RoadmapRepositoryPort,
    SQLiteRoadmapRepository,
)
from app.schemas.roadmaps import (
    GenerateRoadmapRequest,
    LearningRoadmapResponse,
    RoadmapHistoryResponse,
    ToggleTaskRequest,
)
from app.services.ai_provider import AIOrchestrator, build_ai_provider
from app.services.roadmap_service import RoadmapService

router = APIRouter(tags=["Adaptive Learning Roadmaps"])

TASK_ID_PATTERN = r"^task_[a-z]+_[a-f0-9]{10}$"

_roadmap_repository_cache: dict[str, SQLiteRoadmapRepository] = {}


def get_roadmap_repository(
    settings: Annotated[Settings, Depends(get_settings)],
) -> RoadmapRepositoryPort:
    """Return active PostgreSQL (RLS) or SQLite roadmap repository."""
    if settings.postgres_configured:
        return PostgresRoadmapRepository(settings.database_url)
    repo = _roadmap_repository_cache.get(settings.database_path)
    if repo is None:
        repo = SQLiteRoadmapRepository(settings.database_path)
        _roadmap_repository_cache[settings.database_path] = repo
    return repo


def get_roadmap_service(
    roadmap_repo: Annotated[RoadmapRepositoryPort, Depends(get_roadmap_repository)],
    career_repo: Annotated[CareerRepositoryPort, Depends(get_career_repository)],
    assessment_repo: Annotated[AssessmentRepositoryPort, Depends(get_assessment_repository)],
    settings: Annotated[Settings, Depends(get_settings)],
    orchestrator: Annotated[AIOrchestrator, Depends(get_ai_orchestrator)],
) -> RoadmapService:
    """Construct RoadmapService wired with persistence and AIOrchestrator."""
    return RoadmapService(
        roadmap_repo=roadmap_repo,
        career_repo=career_repo,
        assessment_repo=assessment_repo,
        ai_provider=build_ai_provider(settings),
        orchestrator=orchestrator,
    )


@router.get(
    "/roadmaps/current",
    response_model=LearningRoadmapResponse | None,
    summary="Get Current Adaptive Learning Roadmap",
    dependencies=[Depends(enforce_rate_limit)],
)
async def get_current_roadmap(
    client_id: Annotated[str, Depends(require_client_id)],
    service: Annotated[RoadmapService, Depends(get_roadmap_service)],
) -> LearningRoadmapResponse | None:
    """Return the active adaptive learning roadmap, synchronizing upstream updates if needed."""
    return await service.get_current_roadmap(client_id=client_id)


@router.post(
    "/roadmaps/generate",
    response_model=LearningRoadmapResponse,
    summary="Generate or Adapt Target Career Roadmap",
    dependencies=[Depends(enforce_rate_limit)],
)
async def generate_roadmap(
    payload: GenerateRoadmapRequest,
    client_id: Annotated[str, Depends(require_client_id)],
    service: Annotated[RoadmapService, Depends(get_roadmap_service)],
) -> LearningRoadmapResponse:
    """Generate or adapt a weekly/daily learning roadmap for the requested career."""
    return await service.generate_roadmap(
        client_id=client_id,
        career_id=payload.career_id,
        trigger_source="career_selected",
    )


@router.post(
    "/roadmaps/tasks/{task_id}",
    response_model=LearningRoadmapResponse,
    summary="Toggle Learning Roadmap Task Completion",
    dependencies=[Depends(enforce_rate_limit)],
)
async def toggle_roadmap_task(
    task_id: Annotated[str, Path(pattern=TASK_ID_PATTERN)],
    payload: ToggleTaskRequest,
    client_id: Annotated[str, Depends(require_client_id)],
    service: Annotated[RoadmapService, Depends(get_roadmap_service)],
) -> LearningRoadmapResponse:
    """Persist completion state for a roadmap task and recalculate remaining effort."""
    return service.toggle_task(
        client_id=client_id,
        task_id=task_id,
        completed=payload.completed,
        career_id=payload.career_id,
    )


@router.get(
    "/roadmaps/history",
    response_model=RoadmapHistoryResponse,
    summary="List Roadmap Adaptation History",
    dependencies=[Depends(enforce_rate_limit)],
)
async def list_roadmap_history(
    client_id: Annotated[str, Depends(require_client_id)],
    service: Annotated[RoadmapService, Depends(get_roadmap_service)],
) -> RoadmapHistoryResponse:
    """Return chronological roadmap adaptation logs for the active workspace."""
    return service.get_history(client_id=client_id)
