"""Versioned API endpoints for the Phase 2 Intelligent Skill Assessment Engine."""

import re
from typing import Annotated

from fastapi import APIRouter, Depends, Header, Path, Request, status

from app.api.v1.dependencies_ai import get_ai_orchestrator
from app.core.auth import (
    AuthenticatedUser,
    require_authenticated_user,
)
from app.core.config import Settings, get_settings
from app.core.rate_limit import SlidingWindowRateLimiter, extract_rate_limit_key
from app.repositories.assessment_repository import (
    AssessmentRepositoryPort,
    SQLiteAssessmentRepository,
)
from app.repositories.career_repository import SQLiteCareerRepository
from app.repositories.postgres_repositories import (
    PostgresAssessmentRepository,
    PostgresCareerRepository,
    PostgresRoadmapRepository,
    PostgresSkillGapRepository,
)
from app.repositories.roadmap_repository import SQLiteRoadmapRepository
from app.repositories.skill_gap_repository import SQLiteSkillGapRepository
from app.schemas.assessments import (
    AssessmentCatalogResponse,
    AssessmentHistoryResponse,
    AssessmentResultResponse,
    NextQuestionResponse,
    StartAssessmentRequest,
    StartAssessmentResponse,
    StudentSkillProfileResponse,
    SubmitAnswerRequest,
    SubmitAnswerResponse,
)
from app.services.ai_provider import AIOrchestrator, build_ai_provider
from app.services.assessment_service import AssessmentService
from app.services.career_service import CareerService
from app.services.roadmap_service import RoadmapService
from app.services.skill_gap_service import SkillGapService

router = APIRouter(tags=["Assessments & Skills"])

CLIENT_ID_PATTERN = re.compile(r"^[a-fA-F0-9-]{8,64}$")
SESSION_ID_PATTERN = r"^[a-fA-F0-9-]{36}$"

_repository_cache: dict[str, SQLiteAssessmentRepository] = {}
_rate_limiter_cache: dict[int, SlidingWindowRateLimiter] = {}


def get_assessment_repository(
    settings: Annotated[Settings, Depends(get_settings)],
) -> AssessmentRepositoryPort:
    """Return active PostgreSQL (RLS) or SQLite assessment repository."""
    if settings.postgres_configured:
        return PostgresAssessmentRepository(settings.database_url)
    repo = _repository_cache.get(settings.database_path)
    if repo is None:
        repo = SQLiteAssessmentRepository(settings.database_path)
        _repository_cache[settings.database_path] = repo
    return repo


def get_assessment_service(
    repo: Annotated[AssessmentRepositoryPort, Depends(get_assessment_repository)],
) -> AssessmentService:
    """Dependency providing AssessmentService backed by active repository."""
    return AssessmentService(repo)


def enforce_rate_limit(
    request: Request,
    settings: Annotated[Settings, Depends(get_settings)],
) -> None:
    """Enforce reasonable per-client request limits."""
    limiter = _rate_limiter_cache.get(settings.rate_limit_per_minute)
    if limiter is None:
        limiter = SlidingWindowRateLimiter(
            max_requests=settings.rate_limit_per_minute,
            window_seconds=60,
        )
        _rate_limiter_cache[settings.rate_limit_per_minute] = limiter
    limiter.check(extract_rate_limit_key(request))


def require_client_id(
    user: Annotated[AuthenticatedUser, Depends(require_authenticated_user)],
) -> str:
    """Resolve caller identity strictly from verified JWT claims (or test-only legacy header)."""
    return user.user_id


@router.get(
    "/assessments",
    response_model=AssessmentCatalogResponse,
    summary="List Available Skill Assessments",
    dependencies=[Depends(enforce_rate_limit)],
)
def list_assessments(
    service: Annotated[AssessmentService, Depends(get_assessment_service)],
) -> AssessmentCatalogResponse:
    """Return available assessment categories, counts, and instructions."""
    return service.list_assessments()


@router.post(
    "/assessments/sessions",
    response_model=StartAssessmentResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Start an Adaptive Assessment Session",
    dependencies=[Depends(enforce_rate_limit)],
)
def start_assessment_session(
    payload: StartAssessmentRequest,
    client_id: Annotated[str, Depends(require_client_id)],
    service: Annotated[AssessmentService, Depends(get_assessment_service)],
) -> StartAssessmentResponse:
    """Create an isolated assessment session and return the calibrated first question."""
    return service.start_session(client_id=client_id, payload=payload)


@router.get(
    "/assessments/sessions/{session_id}/next-question",
    response_model=NextQuestionResponse,
    summary="Get Current or Next Adaptive Question",
    dependencies=[Depends(enforce_rate_limit)],
)
def get_next_question(
    session_id: Annotated[str, Path(pattern=SESSION_ID_PATTERN)],
    client_id: Annotated[str, Depends(require_client_id)],
    service: Annotated[AssessmentService, Depends(get_assessment_service)],
    x_session_token: Annotated[str | None, Header(alias="X-Session-Token")] = None,
) -> NextQuestionResponse:
    """Retrieve the active or next adaptive question for an authorized session."""
    return service.get_next_question(
        session_id=session_id,
        session_token=x_session_token,
        client_id=client_id,
    )


@router.post(
    "/assessments/sessions/{session_id}/answer",
    response_model=SubmitAnswerResponse,
    summary="Submit Answer or Skip Question",
    dependencies=[Depends(enforce_rate_limit)],
)
def submit_answer(
    session_id: Annotated[str, Path(pattern=SESSION_ID_PATTERN)],
    payload: SubmitAnswerRequest,
    client_id: Annotated[str, Depends(require_client_id)],
    service: Annotated[AssessmentService, Depends(get_assessment_service)],
    x_session_token: Annotated[str | None, Header(alias="X-Session-Token")] = None,
) -> SubmitAnswerResponse:
    """Submit an answer authoritatively, prevent duplicates, and advance adaptive difficulty."""
    return service.submit_answer(
        session_id=session_id,
        session_token=x_session_token,
        client_id=client_id,
        payload=payload,
    )


@router.post(
    "/assessments/sessions/{session_id}/complete",
    response_model=AssessmentResultResponse,
    summary="Complete Assessment and Generate Evaluation",
    dependencies=[Depends(enforce_rate_limit)],
)
async def complete_assessment(
    session_id: Annotated[str, Path(pattern=SESSION_ID_PATTERN)],
    client_id: Annotated[str, Depends(require_client_id)],
    service: Annotated[AssessmentService, Depends(get_assessment_service)],
    repo: Annotated[AssessmentRepositoryPort, Depends(get_assessment_repository)],
    settings: Annotated[Settings, Depends(get_settings)],
    orchestrator: Annotated[AIOrchestrator, Depends(get_ai_orchestrator)],
    x_session_token: Annotated[str | None, Header(alias="X-Session-Token")] = None,
) -> AssessmentResultResponse:
    """Complete the assessment (including early/incomplete) and recalculate recommendations."""
    result = service.complete_session(
        session_id=session_id,
        session_token=x_session_token,
        client_id=client_id,
    )
    career_repo = (
        PostgresCareerRepository(settings.database_url)
        if settings.postgres_configured
        else SQLiteCareerRepository(settings.database_path)
    )
    ai_provider = build_ai_provider(settings)
    career_service = CareerService(
        career_repo=career_repo,
        assessment_repo=repo,
        ai_provider=ai_provider,
        orchestrator=orchestrator,
    )
    recs = await career_service.refresh_recommendations(
        client_id=client_id,
        trigger_source="assessment_completed",
    )
    if recs.recommendations:
        gap_repo = (
            PostgresSkillGapRepository(settings.database_url)
            if settings.postgres_configured
            else SQLiteSkillGapRepository(settings.database_path)
        )
        gap_service = SkillGapService(
            gap_repo=gap_repo,
            career_repo=career_repo,
            assessment_repo=repo,
            ai_provider=ai_provider,
            orchestrator=orchestrator,
        )
        await gap_service.recalculate_skill_gap(
            client_id=client_id,
            career_id=recs.recommendations[0].career_id,
            trigger_source="assessment_completed",
        )
    roadmap_repo = (
        PostgresRoadmapRepository(settings.database_url)
        if settings.postgres_configured
        else SQLiteRoadmapRepository(settings.database_path)
    )
    roadmap_service = RoadmapService(
        roadmap_repo=roadmap_repo,
        career_repo=career_repo,
        assessment_repo=repo,
        ai_provider=ai_provider,
        orchestrator=orchestrator,
    )
    await roadmap_service.adapt_existing_roadmap_if_present(
        client_id=client_id,
        trigger_source="assessment_completed",
    )
    return result


@router.get(
    "/assessments/sessions/{session_id}/results",
    response_model=AssessmentResultResponse,
    summary="Retrieve Completed Assessment Results",
    dependencies=[Depends(enforce_rate_limit)],
)
def get_assessment_results(
    session_id: Annotated[str, Path(pattern=SESSION_ID_PATTERN)],
    client_id: Annotated[str, Depends(require_client_id)],
    service: Annotated[AssessmentService, Depends(get_assessment_service)],
    x_session_token: Annotated[str | None, Header(alias="X-Session-Token")] = None,
) -> AssessmentResultResponse:
    """Retrieve stored evaluation results and question explanations for a completed session."""
    return service.get_session_results(
        session_id=session_id,
        session_token=x_session_token,
        client_id=client_id,
    )


@router.get(
    "/assessments/history",
    response_model=AssessmentHistoryResponse,
    summary="Retrieve Client Assessment History",
    dependencies=[Depends(enforce_rate_limit)],
)
def get_assessment_history(
    client_id: Annotated[str, Depends(require_client_id)],
    service: Annotated[AssessmentService, Depends(get_assessment_service)],
) -> AssessmentHistoryResponse:
    """List completed assessments stored for this anonymous development client."""
    return service.get_client_history(client_id=client_id)


@router.get(
    "/skills/profile",
    response_model=StudentSkillProfileResponse,
    summary="Retrieve Structured Student Skill Profile",
    dependencies=[Depends(enforce_rate_limit)],
)
def get_skill_profile(
    client_id: Annotated[str, Depends(require_client_id)],
    service: Annotated[AssessmentService, Depends(get_assessment_service)],
) -> StudentSkillProfileResponse:
    """Return aggregated multi-category skill profile built from completed assessments."""
    return service.get_client_skill_profile(client_id=client_id)
