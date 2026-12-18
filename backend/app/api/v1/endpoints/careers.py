"""Versioned API endpoints for Phase 3 student profiles, careers, and recommendations."""

from typing import Annotated

from fastapi import APIRouter, Depends, Path, Query, status

from app.api.v1.dependencies_ai import get_ai_orchestrator
from app.api.v1.endpoints.assessments import (
    enforce_rate_limit,
    get_assessment_repository,
    require_client_id,
)
from app.core.config import Settings, get_settings
from app.repositories.assessment_repository import AssessmentRepositoryPort
from app.repositories.career_repository import CareerRepositoryPort, SQLiteCareerRepository
from app.repositories.postgres_repositories import PostgresCareerRepository
from app.schemas.careers import (
    CareerCatalogResponse,
    CareerCompareRequest,
    CareerCompareResponse,
    CareerDetailResponse,
    RecommendationHistoryResponse,
    RecommendationListResponse,
    SaveCareerRequest,
    SavedCareerEntry,
    SavedCareersResponse,
    StudentCareerProfileRequest,
    StudentCareerProfileResponse,
)
from app.services.ai_provider import AIOrchestrator, build_ai_provider
from app.services.career_service import CareerService

router = APIRouter(tags=["Profiles, Careers & Recommendations"])

CAREER_ID_PATTERN = r"^[a-z0-9_]{2,64}$"

_career_repository_cache: dict[str, SQLiteCareerRepository] = {}


def get_career_repository(
    settings: Annotated[Settings, Depends(get_settings)],
) -> CareerRepositoryPort:
    """Return active PostgreSQL (RLS) or SQLite career repository."""
    if settings.postgres_configured:
        return PostgresCareerRepository(settings.database_url)
    repo = _career_repository_cache.get(settings.database_path)
    if repo is None:
        repo = SQLiteCareerRepository(settings.database_path)
        _career_repository_cache[settings.database_path] = repo
    return repo


def get_career_service(
    career_repo: Annotated[CareerRepositoryPort, Depends(get_career_repository)],
    assessment_repo: Annotated[AssessmentRepositoryPort, Depends(get_assessment_repository)],
    settings: Annotated[Settings, Depends(get_settings)],
    orchestrator: Annotated[AIOrchestrator, Depends(get_ai_orchestrator)],
) -> CareerService:
    """Construct CareerService wired with persistence and provider-agnostic AI orchestrator."""
    ai_provider = build_ai_provider(settings)
    return CareerService(
        career_repo=career_repo,
        assessment_repo=assessment_repo,
        ai_provider=ai_provider,
        orchestrator=orchestrator,
    )


@router.get(
    "/profile",
    response_model=StudentCareerProfileResponse,
    summary="Get Student Career Profile",
    dependencies=[Depends(enforce_rate_limit)],
)
async def get_student_profile(
    client_id: Annotated[str, Depends(require_client_id)],
    service: Annotated[CareerService, Depends(get_career_service)],
) -> StudentCareerProfileResponse:
    """Retrieve student onboarding profile and assessment-verified skill list."""
    return service.get_profile(client_id=client_id)


@router.put(
    "/profile",
    response_model=StudentCareerProfileResponse,
    summary="Create or Update Student Career Profile",
    dependencies=[Depends(enforce_rate_limit)],
)
async def upsert_student_profile(
    payload: StudentCareerProfileRequest,
    client_id: Annotated[str, Depends(require_client_id)],
    service: Annotated[CareerService, Depends(get_career_service)],
) -> StudentCareerProfileResponse:
    """Validate and save student career profile, refreshing recommendations."""
    return await service.upsert_profile(client_id=client_id, payload=payload)


@router.get(
    "/careers",
    response_model=CareerCatalogResponse,
    summary="List Curated Career Catalog",
    dependencies=[Depends(enforce_rate_limit)],
)
async def list_careers(
    client_id: Annotated[str, Depends(require_client_id)],
    service: Annotated[CareerService, Depends(get_career_service)],
    domain: Annotated[str | None, Query(max_length=60)] = None,
    search: Annotated[str | None, Query(max_length=100)] = None,
) -> CareerCatalogResponse:
    """List all 15 supported career paths with optional domain or keyword filter."""
    return service.list_careers(client_id=client_id, domain=domain, search=search)


@router.get(
    "/careers/saved/list",
    response_model=SavedCareersResponse,
    summary="List Saved Career Preferences",
    dependencies=[Depends(enforce_rate_limit)],
)
async def list_saved_careers(
    client_id: Annotated[str, Depends(require_client_id)],
    service: Annotated[CareerService, Depends(get_career_service)],
) -> SavedCareersResponse:
    """List bookmarked careers for the current workspace."""
    return service.list_saved_careers(client_id=client_id)


@router.post(
    "/careers/saved",
    response_model=SavedCareerEntry,
    status_code=status.HTTP_201_CREATED,
    summary="Save Preferred Career",
    dependencies=[Depends(enforce_rate_limit)],
)
async def save_career(
    payload: SaveCareerRequest,
    client_id: Annotated[str, Depends(require_client_id)],
    service: Annotated[CareerService, Depends(get_career_service)],
) -> SavedCareerEntry:
    """Bookmark a preferred career path."""
    return service.save_career_preference(
        client_id=client_id,
        career_id=payload.career_id,
        notes=payload.notes,
    )


@router.delete(
    "/careers/saved/{career_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Remove Saved Career Preference",
    dependencies=[Depends(enforce_rate_limit)],
)
async def delete_saved_career(
    career_id: Annotated[str, Path(pattern=CAREER_ID_PATTERN)],
    client_id: Annotated[str, Depends(require_client_id)],
    service: Annotated[CareerService, Depends(get_career_service)],
) -> None:
    """Remove a saved career preference."""
    service.remove_saved_career(client_id=client_id, career_id=career_id)


@router.post(
    "/careers/compare",
    response_model=CareerCompareResponse,
    summary="Compare 2 to 3 Careers Side-by-Side",
    dependencies=[Depends(enforce_rate_limit)],
)
async def compare_careers(
    payload: CareerCompareRequest,
    client_id: Annotated[str, Depends(require_client_id)],
    service: Annotated[CareerService, Depends(get_career_service)],
) -> CareerCompareResponse:
    """Compare selected careers with personalized alignment and curriculum details."""
    return service.compare_careers(client_id=client_id, career_ids=payload.career_ids)


@router.get(
    "/careers/{career_id}",
    response_model=CareerDetailResponse,
    summary="Get Individual Career Details",
    dependencies=[Depends(enforce_rate_limit)],
)
async def get_career_detail(
    career_id: Annotated[str, Path(pattern=CAREER_ID_PATTERN)],
    client_id: Annotated[str, Depends(require_client_id)],
    service: Annotated[CareerService, Depends(get_career_service)],
) -> CareerDetailResponse:
    """Retrieve complete career blueprint and personalized alignment breakdown."""
    return service.get_career_detail(client_id=client_id, career_id=career_id)


@router.get(
    "/recommendations",
    response_model=RecommendationListResponse,
    summary="Get Personalized Career Recommendations",
    dependencies=[Depends(enforce_rate_limit)],
)
async def get_recommendations(
    client_id: Annotated[str, Depends(require_client_id)],
    service: Annotated[CareerService, Depends(get_career_service)],
) -> RecommendationListResponse:
    """Return ranked career recommendations synchronized with profile and assessments."""
    return await service.get_recommendations(client_id=client_id)


@router.post(
    "/recommendations/refresh",
    response_model=RecommendationListResponse,
    summary="Recalculate Career Recommendations",
    dependencies=[Depends(enforce_rate_limit)],
)
async def refresh_recommendations(
    client_id: Annotated[str, Depends(require_client_id)],
    service: Annotated[CareerService, Depends(get_career_service)],
) -> RecommendationListResponse:
    """Force recalculation of ranked recommendations and save a new history snapshot."""
    return await service.refresh_recommendations(
        client_id=client_id,
        trigger_source="manual_refresh",
    )


@router.get(
    "/recommendations/history",
    response_model=RecommendationHistoryResponse,
    summary="List Recommendation Snapshot History",
    dependencies=[Depends(enforce_rate_limit)],
)
async def get_recommendation_history(
    client_id: Annotated[str, Depends(require_client_id)],
    service: Annotated[CareerService, Depends(get_career_service)],
) -> RecommendationHistoryResponse:
    """Return chronological history of recommendation updates."""
    return service.get_recommendation_history(client_id=client_id)
