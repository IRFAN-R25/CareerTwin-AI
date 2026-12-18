"""Versioned API endpoints for Phase 8 AI Telemetry and Career Mentor."""

from typing import Annotated

from fastapi import APIRouter, Depends, Path
from fastapi.responses import StreamingResponse

from app.api.v1.dependencies_ai import get_ai_orchestrator, get_ai_repository
from app.api.v1.endpoints.assessments import (
    enforce_rate_limit,
    get_assessment_repository,
    require_client_id,
)
from app.api.v1.endpoints.careers import get_career_repository
from app.api.v1.endpoints.interviews import get_interview_repository
from app.api.v1.endpoints.resumes import get_resume_repository
from app.api.v1.endpoints.roadmaps import get_roadmap_repository
from app.api.v1.endpoints.skill_gaps import get_skill_gap_repository
from app.core.config import Settings, get_settings
from app.repositories.ai_repository import AIRepositoryPort
from app.repositories.assessment_repository import AssessmentRepositoryPort
from app.repositories.career_repository import CareerRepositoryPort
from app.repositories.interview_repository import InterviewRepositoryPort
from app.repositories.resume_repository import ResumeRepositoryPort
from app.repositories.roadmap_repository import RoadmapRepositoryPort
from app.repositories.skill_gap_repository import SkillGapRepositoryPort
from app.schemas.mentor import (
    AIStatusResponse,
    AIUsageSummaryResponse,
    DeleteConversationResponse,
    MentorChatRequest,
    MentorChatResponse,
    MentorConversationDetail,
    MentorConversationListResponse,
)
from app.services.ai_provider import AIOrchestrator
from app.services.mentor_service import MentorService

router = APIRouter(tags=["AI & Career Mentor"])

CONVERSATION_ID_PATTERN = r"^[a-f0-9-]{36}$"


def get_mentor_service(
    settings: Annotated[Settings, Depends(get_settings)],
    orchestrator: Annotated[AIOrchestrator, Depends(get_ai_orchestrator)],
    ai_repo: Annotated[AIRepositoryPort, Depends(get_ai_repository)],
    assessment_repo: Annotated[AssessmentRepositoryPort, Depends(get_assessment_repository)],
    career_repo: Annotated[CareerRepositoryPort, Depends(get_career_repository)],
    skill_gap_repo: Annotated[SkillGapRepositoryPort, Depends(get_skill_gap_repository)],
    roadmap_repo: Annotated[RoadmapRepositoryPort, Depends(get_roadmap_repository)],
    interview_repo: Annotated[InterviewRepositoryPort, Depends(get_interview_repository)],
    resume_repo: Annotated[ResumeRepositoryPort, Depends(get_resume_repository)],
) -> MentorService:
    """Construct MentorService wired with all authorized student repositories."""
    return MentorService(
        settings=settings,
        orchestrator=orchestrator,
        ai_repo=ai_repo,
        assessment_repo=assessment_repo,
        career_repo=career_repo,
        skill_gap_repo=skill_gap_repo,
        roadmap_repo=roadmap_repo,
        interview_repo=interview_repo,
        resume_repo=resume_repo,
    )


@router.get(
    "/ai/status",
    response_model=AIStatusResponse,
    summary="Inspect AI Provider Mode & Budget Status",
    dependencies=[Depends(enforce_rate_limit)],
)
async def get_ai_status(
    client_id: Annotated[str, Depends(require_client_id)],
    service: Annotated[MentorService, Depends(get_mentor_service)],
) -> AIStatusResponse:
    """Return active AI provider mode label and remaining daily budget."""
    return service.get_ai_status(user_id=client_id)


@router.get(
    "/ai/usage",
    response_model=AIUsageSummaryResponse,
    summary="Inspect User AI Telemetry Summary",
    dependencies=[Depends(enforce_rate_limit)],
)
async def get_ai_usage_summary(
    client_id: Annotated[str, Depends(require_client_id)],
    service: Annotated[MentorService, Depends(get_mentor_service)],
) -> AIUsageSummaryResponse:
    """Return non-PII AI usage statistics scoped to the authenticated student."""
    return service.get_usage_summary(user_id=client_id)


@router.get(
    "/mentor/conversations",
    response_model=MentorConversationListResponse,
    summary="List Career Mentor Conversations",
    dependencies=[Depends(enforce_rate_limit)],
)
async def list_mentor_conversations(
    client_id: Annotated[str, Depends(require_client_id)],
    service: Annotated[MentorService, Depends(get_mentor_service)],
) -> MentorConversationListResponse:
    """Return persisted Career Mentor threads owned by the authenticated student."""
    return service.list_conversations(user_id=client_id)


@router.get(
    "/mentor/conversations/{conversation_id}",
    response_model=MentorConversationDetail,
    summary="Get Career Mentor Conversation Detail",
    dependencies=[Depends(enforce_rate_limit)],
)
async def get_mentor_conversation(
    conversation_id: Annotated[str, Path(pattern=CONVERSATION_ID_PATTERN)],
    client_id: Annotated[str, Depends(require_client_id)],
    service: Annotated[MentorService, Depends(get_mentor_service)],
) -> MentorConversationDetail:
    """Load full conversation thread and grounded student intelligence snapshot."""
    return service.get_conversation_detail(user_id=client_id, conversation_id=conversation_id)


@router.post(
    "/mentor/chat",
    response_model=MentorChatResponse,
    summary="Send Career Mentor Question",
    dependencies=[Depends(enforce_rate_limit)],
)
async def post_mentor_chat(
    payload: MentorChatRequest,
    client_id: Annotated[str, Depends(require_client_id)],
    service: Annotated[MentorService, Depends(get_mentor_service)],
) -> MentorChatResponse:
    """Send a question to Career Mentor and persist verified grounded reply."""
    return await service.chat(
        user_id=client_id,
        message=payload.message,
        conversation_id=payload.conversation_id,
    )


@router.post(
    "/mentor/chat/stream",
    summary="Stream Career Mentor Response (SSE)",
    dependencies=[Depends(enforce_rate_limit)],
)
async def stream_mentor_chat(
    payload: MentorChatRequest,
    client_id: Annotated[str, Depends(require_client_id)],
    service: Annotated[MentorService, Depends(get_mentor_service)],
) -> StreamingResponse:
    """Stream grounded Career Mentor response tokens over Server-Sent Events."""
    return StreamingResponse(
        service.stream_chat(
            user_id=client_id,
            message=payload.message,
            conversation_id=payload.conversation_id,
        ),
        media_type="text/event-stream",
        headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"},
    )


@router.delete(
    "/mentor/conversations/{conversation_id}",
    response_model=DeleteConversationResponse,
    summary="Delete Career Mentor Conversation",
    dependencies=[Depends(enforce_rate_limit)],
)
async def delete_mentor_conversation(
    conversation_id: Annotated[str, Path(pattern=CONVERSATION_ID_PATTERN)],
    client_id: Annotated[str, Depends(require_client_id)],
    service: Annotated[MentorService, Depends(get_mentor_service)],
) -> DeleteConversationResponse:
    """Permanently delete a Career Mentor conversation and its messages."""
    return service.delete_conversation(user_id=client_id, conversation_id=conversation_id)
