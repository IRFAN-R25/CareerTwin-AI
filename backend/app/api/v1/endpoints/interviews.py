"""Versioned API endpoints for Phase 6 Intelligent Mock Interview."""

from typing import Annotated

from fastapi import APIRouter, Depends, Path

from app.api.v1.dependencies_ai import get_ai_orchestrator
from app.api.v1.endpoints.assessments import (
    SESSION_ID_PATTERN,
    enforce_rate_limit,
    get_assessment_repository,
    require_client_id,
)
from app.api.v1.endpoints.careers import get_career_repository
from app.core.config import Settings, get_settings
from app.repositories.assessment_repository import AssessmentRepositoryPort
from app.repositories.career_repository import CareerRepositoryPort
from app.repositories.interview_repository import (
    InterviewRepositoryPort,
    SQLiteInterviewRepository,
)
from app.repositories.postgres_repositories import PostgresInterviewRepository
from app.schemas.interviews import (
    InterviewHistoryResponse,
    InterviewSessionDetail,
    StartInterviewRequest,
    SubmitInterviewAnswerRequest,
)
from app.services.ai_provider import AIOrchestrator, build_ai_provider
from app.services.interview_service import InterviewService

router = APIRouter(tags=["Mock Interviews"])

_interview_repository_cache: dict[str, SQLiteInterviewRepository] = {}


def get_interview_repository(
    settings: Annotated[Settings, Depends(get_settings)],
) -> InterviewRepositoryPort:
    """Return active PostgreSQL (RLS) or SQLite interview repository."""
    if settings.postgres_configured:
        return PostgresInterviewRepository(settings.database_url)
    repo = _interview_repository_cache.get(settings.database_path)
    if repo is None:
        repo = SQLiteInterviewRepository(settings.database_path)
        _interview_repository_cache[settings.database_path] = repo
    return repo


def get_interview_service(
    interview_repo: Annotated[InterviewRepositoryPort, Depends(get_interview_repository)],
    career_repo: Annotated[CareerRepositoryPort, Depends(get_career_repository)],
    assessment_repo: Annotated[AssessmentRepositoryPort, Depends(get_assessment_repository)],
    settings: Annotated[Settings, Depends(get_settings)],
    orchestrator: Annotated[AIOrchestrator, Depends(get_ai_orchestrator)],
) -> InterviewService:
    """Construct InterviewService wired with persistence and AIOrchestrator."""
    return InterviewService(
        interview_repo=interview_repo,
        career_repo=career_repo,
        assessment_repo=assessment_repo,
        ai_provider=build_ai_provider(settings),
        orchestrator=orchestrator,
    )


@router.post(
    "/interviews/sessions",
    response_model=InterviewSessionDetail,
    summary="Start Personalized Mock Interview Session",
    dependencies=[Depends(enforce_rate_limit)],
)
async def start_interview_session(
    payload: StartInterviewRequest,
    client_id: Annotated[str, Depends(require_client_id)],
    service: Annotated[InterviewService, Depends(get_interview_service)],
) -> InterviewSessionDetail:
    """Create a Technical or HR interview session tailored to career and verified skill gaps."""
    return await service.start_session(
        client_id=client_id,
        career_id=payload.career_id,
        mode=payload.mode,
    )


@router.post(
    "/interviews/sessions/{session_id}/answers",
    response_model=InterviewSessionDetail,
    summary="Submit Mock Interview Answer",
    dependencies=[Depends(enforce_rate_limit)],
)
async def submit_interview_answer(
    session_id: Annotated[str, Path(pattern=SESSION_ID_PATTERN)],
    payload: SubmitInterviewAnswerRequest,
    client_id: Annotated[str, Depends(require_client_id)],
    service: Annotated[InterviewService, Depends(get_interview_service)],
) -> InterviewSessionDetail:
    """Evaluate a student text answer using transparent criteria and persist session state."""
    return await service.submit_answer(
        client_id=client_id,
        session_id=session_id,
        question_id=payload.question_id,
        answer_text=payload.answer_text,
    )


@router.get(
    "/interviews/sessions/{session_id}",
    response_model=InterviewSessionDetail,
    summary="Get Mock Interview Session Details",
    dependencies=[Depends(enforce_rate_limit)],
)
async def get_interview_session(
    session_id: Annotated[str, Path(pattern=SESSION_ID_PATTERN)],
    client_id: Annotated[str, Depends(require_client_id)],
    service: Annotated[InterviewService, Depends(get_interview_service)],
) -> InterviewSessionDetail:
    """Retrieve a persisted mock interview session scoped to the active workspace."""
    return service.get_session(client_id=client_id, session_id=session_id)


@router.get(
    "/interviews/history",
    response_model=InterviewHistoryResponse,
    summary="List Mock Interview History",
    dependencies=[Depends(enforce_rate_limit)],
)
async def list_interview_history(
    client_id: Annotated[str, Depends(require_client_id)],
    service: Annotated[InterviewService, Depends(get_interview_service)],
) -> InterviewHistoryResponse:
    """List persisted mock interview sessions and improvement recommendations."""
    return service.get_history(client_id=client_id)
