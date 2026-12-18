"""Versioned API endpoints for Phase 9 Account-Scoped Student Analytics."""

from typing import Annotated

from fastapi import APIRouter, Depends

from app.api.v1.dependencies_ai import get_ai_repository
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
from app.repositories.ai_repository import AIRepositoryPort
from app.repositories.assessment_repository import AssessmentRepositoryPort
from app.repositories.career_repository import CareerRepositoryPort
from app.repositories.interview_repository import InterviewRepositoryPort
from app.repositories.resume_repository import ResumeRepositoryPort
from app.repositories.roadmap_repository import RoadmapRepositoryPort
from app.repositories.skill_gap_repository import SkillGapRepositoryPort
from app.schemas.analytics import StudentAnalyticsOverviewResponse
from app.services.analytics_service import AnalyticsService

router = APIRouter(tags=["Student Analytics"])


def get_analytics_service(
    assessment_repo: Annotated[AssessmentRepositoryPort, Depends(get_assessment_repository)],
    career_repo: Annotated[CareerRepositoryPort, Depends(get_career_repository)],
    skill_gap_repo: Annotated[SkillGapRepositoryPort, Depends(get_skill_gap_repository)],
    roadmap_repo: Annotated[RoadmapRepositoryPort, Depends(get_roadmap_repository)],
    interview_repo: Annotated[InterviewRepositoryPort, Depends(get_interview_repository)],
    resume_repo: Annotated[ResumeRepositoryPort, Depends(get_resume_repository)],
    ai_repo: Annotated[AIRepositoryPort, Depends(get_ai_repository)],
) -> AnalyticsService:
    """Construct AnalyticsService wired strictly with user-scoped repositories."""
    return AnalyticsService(
        assessment_repo=assessment_repo,
        career_repo=career_repo,
        skill_gap_repo=skill_gap_repo,
        roadmap_repo=roadmap_repo,
        interview_repo=interview_repo,
        resume_repo=resume_repo,
        ai_repo=ai_repo,
    )


@router.get(
    "/analytics/overview",
    response_model=StudentAnalyticsOverviewResponse,
    summary="Get Account-Scoped Student Analytics Overview",
    dependencies=[Depends(enforce_rate_limit)],
)
async def get_student_analytics_overview(
    client_id: Annotated[str, Depends(require_client_id)],
    service: Annotated[AnalyticsService, Depends(get_analytics_service)],
) -> StudentAnalyticsOverviewResponse:
    """Aggregate real skill mastery, assessment trends, roadmap, interview & resume history."""
    return service.get_overview(user_id=client_id)
