"""Account management, privacy controls, data export, workspace migration, and deletion."""

import re
from typing import Annotated, Any

from fastapi import APIRouter, Depends
from pydantic import BaseModel, Field

from app.api.v1.endpoints.assessments import enforce_rate_limit
from app.api.v1.endpoints.auth import get_auth_repository
from app.core.auth import AuthenticatedUser, require_authenticated_user
from app.core.config import Settings, get_settings
from app.repositories.auth_repository import SQLiteAuthAndAccountRepository
from app.services.account_service import AccountService

router = APIRouter(tags=["Account & Privacy"])

UUID_OR_CLIENT_REGEX = r"^[a-fA-F0-9-]{8,64}$"
SESSION_ID_REGEX = re.compile(r"^[a-fA-F0-9-]{36}$")


def get_account_service(
    auth_repo: Annotated[SQLiteAuthAndAccountRepository, Depends(get_auth_repository)],
    settings: Annotated[Settings, Depends(get_settings)],
) -> AccountService:
    """Construct AccountService wired with persistence and environment configuration."""
    return AccountService(auth_repo=auth_repo, settings=settings)


class UpdateAccountProfileRequest(BaseModel):
    display_name: str = Field(..., min_length=1, max_length=120)
    daily_learning_minutes: int = Field(..., ge=15, le=480)
    weekly_digest_enabled: bool
    telemetry_opt_in: bool


class ImportWorkspaceRequest(BaseModel):
    source_client_id: str = Field(..., pattern=UUID_OR_CLIENT_REGEX)
    proof_session_id: str = Field(..., pattern=r"^[a-fA-F0-9-]{36}$")
    proof_session_token: str = Field(..., min_length=16, max_length=128)
    consent_confirmed: bool


class DeleteAccountRequest(BaseModel):
    confirmation_phrase: str = Field(..., min_length=5, max_length=64)


@router.get(
    "/account/profile",
    summary="Get Authenticated Student Account Profile",
    dependencies=[Depends(enforce_rate_limit)],
)
async def get_account_profile(
    user: Annotated[AuthenticatedUser, Depends(require_authenticated_user)],
    service: Annotated[AccountService, Depends(get_account_service)],
) -> dict[str, Any]:
    """Return profile preferences and verification metadata for authenticated user."""
    return service.get_account_profile(user=user)


@router.put(
    "/account/profile",
    summary="Update Authenticated Student Account Profile",
    dependencies=[Depends(enforce_rate_limit)],
)
async def update_account_profile(
    payload: UpdateAccountProfileRequest,
    user: Annotated[AuthenticatedUser, Depends(require_authenticated_user)],
    service: Annotated[AccountService, Depends(get_account_service)],
) -> dict[str, Any]:
    """Persist updated account preferences strictly for authenticated user."""
    return service.update_account_profile(
        user=user,
        display_name=payload.display_name,
        daily_learning_minutes=payload.daily_learning_minutes,
        weekly_digest_enabled=payload.weekly_digest_enabled,
        telemetry_opt_in=payload.telemetry_opt_in,
    )


@router.get(
    "/account/export",
    summary="Export Authenticated User Application Data",
    dependencies=[Depends(enforce_rate_limit)],
)
async def export_account_data(
    user: Annotated[AuthenticatedUser, Depends(require_authenticated_user)],
    service: Annotated[AccountService, Depends(get_account_service)],
) -> dict[str, Any]:
    """Export all sanitized records belonging strictly to the authenticated user."""
    return service.export_user_data(user=user)


@router.post(
    "/account/import-workspace",
    summary="Consent-Based Verified Anonymous Workspace Migration",
    dependencies=[Depends(enforce_rate_limit)],
)
async def import_anonymous_workspace(
    payload: ImportWorkspaceRequest,
    user: Annotated[AuthenticatedUser, Depends(require_authenticated_user)],
    service: Annotated[AccountService, Depends(get_account_service)],
) -> dict[str, Any]:
    """Import an anonymous local workspace using explicit consent and session-token proof."""
    return service.import_anonymous_workspace(
        user=user,
        source_client_id=payload.source_client_id,
        proof_session_id=payload.proof_session_id,
        proof_session_token=payload.proof_session_token,
        consent_confirmed=payload.consent_confirmed,
    )


@router.delete(
    "/account",
    summary="Delete Authenticated Account & User-Owned Data",
    dependencies=[Depends(enforce_rate_limit)],
)
async def delete_account(
    payload: DeleteAccountRequest,
    user: Annotated[AuthenticatedUser, Depends(require_authenticated_user)],
    service: Annotated[AccountService, Depends(get_account_service)],
) -> dict[str, Any]:
    """Delete all user-owned application records and external auth account if configured."""
    return await service.delete_account(
        user=user,
        confirmation_phrase=payload.confirmation_phrase,
    )
