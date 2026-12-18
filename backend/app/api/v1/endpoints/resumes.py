"""Versioned API endpoints for Phase 6 Resume Analyzer."""

import re
from typing import Annotated

from fastapi import APIRouter, Depends, File, Form, UploadFile, status

from app.api.v1.dependencies_ai import get_ai_orchestrator
from app.api.v1.endpoints.assessments import enforce_rate_limit, require_client_id
from app.core.config import Settings, get_settings
from app.core.exceptions import AppError
from app.repositories.postgres_repositories import PostgresResumeRepository
from app.repositories.resume_repository import (
    ResumeRepositoryPort,
    SQLiteResumeRepository,
)
from app.schemas.resumes import ResumeAnalysisResponse, ResumeHistoryResponse
from app.services.ai_provider import AIOrchestrator, build_ai_provider
from app.services.resume_parser import MAX_RESUME_BYTES
from app.services.resume_service import ResumeService

router = APIRouter(tags=["Resume Analyzer"])

CAREER_ID_REGEX = re.compile(r"^[a-z0-9_]{2,64}$")

_resume_repository_cache: dict[str, SQLiteResumeRepository] = {}


def get_resume_repository(
    settings: Annotated[Settings, Depends(get_settings)],
) -> ResumeRepositoryPort:
    """Return active PostgreSQL (RLS) or SQLite resume repository."""
    if settings.postgres_configured:
        return PostgresResumeRepository(settings.database_url)
    repo = _resume_repository_cache.get(settings.database_path)
    if repo is None:
        repo = SQLiteResumeRepository(settings.database_path)
        _resume_repository_cache[settings.database_path] = repo
    return repo


def get_resume_service(
    resume_repo: Annotated[ResumeRepositoryPort, Depends(get_resume_repository)],
    settings: Annotated[Settings, Depends(get_settings)],
    orchestrator: Annotated[AIOrchestrator, Depends(get_ai_orchestrator)],
) -> ResumeService:
    """Construct ResumeService wired with persistence and AIOrchestrator."""
    return ResumeService(
        resume_repo=resume_repo,
        ai_provider=build_ai_provider(settings),
        orchestrator=orchestrator,
    )


@router.post(
    "/resumes/analyze",
    response_model=ResumeAnalysisResponse,
    summary="Analyze Uploaded PDF or Text Resume",
    dependencies=[Depends(enforce_rate_limit)],
)
async def analyze_resume(
    client_id: Annotated[str, Depends(require_client_id)],
    service: Annotated[ResumeService, Depends(get_resume_service)],
    file: Annotated[UploadFile, File(...)],
    career_id: Annotated[str, Form(...)],
    job_description: Annotated[str, Form()] = "",
    ai_resume_consent: Annotated[bool, Form()] = False,
) -> ResumeAnalysisResponse:
    """Safely extract uploaded resume text in memory and compare against career/JD."""
    if not CAREER_ID_REGEX.match(career_id):
        raise AppError(
            message="Invalid target career identifier.",
            code="INVALID_CAREER_ID",
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
        )

    if len(job_description) > 4000:
        raise AppError(
            message="Job description input must be 4,000 characters or fewer.",
            code="JOB_DESCRIPTION_TOO_LONG",
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
        )

    # Read bounded +1 byte so huge payloads abort safely without buffering arbitrary memory
    raw_bytes = await file.read(MAX_RESUME_BYTES + 1)
    await file.close()

    return await service.analyze_upload(
        client_id=client_id,
        career_id=career_id,
        job_description=job_description,
        filename=file.filename,
        content_type=file.content_type,
        raw_bytes=raw_bytes,
        ai_resume_consent=ai_resume_consent,
    )


@router.get(
    "/resumes/history",
    response_model=ResumeHistoryResponse,
    summary="List Resume Analysis History",
    dependencies=[Depends(enforce_rate_limit)],
)
async def list_resume_history(
    client_id: Annotated[str, Depends(require_client_id)],
    service: Annotated[ResumeService, Depends(get_resume_service)],
) -> ResumeHistoryResponse:
    """List non-PII resume analysis summaries for the active workspace."""
    return service.get_history(client_id=client_id)
