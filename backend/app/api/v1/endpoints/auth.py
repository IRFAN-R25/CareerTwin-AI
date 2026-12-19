"""Authentication metadata, asymmetric JWKS, and isolated test auth endpoints."""

import re
import uuid
from typing import Annotated, Any

from fastapi import APIRouter, Depends, Request, status
from pydantic import BaseModel, Field, field_validator

from app.core.auth import (
    AuthenticatedUser,
    get_isolated_key_manager,
    require_authenticated_user,
)
from app.core.config import Settings, get_settings
from app.core.exceptions import AppError
from app.core.rate_limit import SlidingWindowRateLimiter, extract_rate_limit_key
from app.repositories.auth_repository import (
    AuthAndAccountRepositoryPort,
    SQLiteAuthAndAccountRepository,
    verify_secret,
)
from app.repositories.postgres_repositories import PostgresAuthAndAccountRepository

router = APIRouter(tags=["Authentication"])

EMAIL_REGEX = re.compile(r"^[^\s@]+@[^\s@]+\.[^\s@]+$")

_auth_repo_cache: dict[str, SQLiteAuthAndAccountRepository] = {}
_auth_rate_limiter_cache: dict[int, SlidingWindowRateLimiter] = {}


def get_auth_repository(
    settings: Annotated[Settings, Depends(get_settings)],
) -> AuthAndAccountRepositoryPort:
    """Return PostgreSQL + RLS or SQLite account persistence repository."""
    if settings.postgres_configured:
        return PostgresAuthAndAccountRepository(settings.database_url)
    repo = _auth_repo_cache.get(settings.database_path)
    if repo is None:
        repo = SQLiteAuthAndAccountRepository(settings.database_path)
        _auth_repo_cache[settings.database_path] = repo
    return repo


def _ensure_sqlite_isolated_repo(
    repo: AuthAndAccountRepositoryPort,
) -> SQLiteAuthAndAccountRepository:
    if not isinstance(repo, SQLiteAuthAndAccountRepository):
        raise AppError(
            message="Local test auth requires isolated SQLite test persistence.",
            code="ISOLATED_AUTH_DISABLED",
            status_code=status.HTTP_403_FORBIDDEN,
        )
    return repo


def enforce_auth_rate_limit(
    request: Request,
    settings: Annotated[Settings, Depends(get_settings)],
) -> None:
    """Enforce stricter rate limit on authentication endpoints."""
    limiter = _auth_rate_limiter_cache.get(settings.auth_rate_limit_per_minute)
    if limiter is None:
        limiter = SlidingWindowRateLimiter(
            max_requests=settings.auth_rate_limit_per_minute,
            window_seconds=60,
        )
        _auth_rate_limiter_cache[settings.auth_rate_limit_per_minute] = limiter
    limiter.check(extract_rate_limit_key(request, scope="auth"))


class RegisterRequest(BaseModel):
    full_name: str = Field(..., min_length=2, max_length=120)
    email: str = Field(..., min_length=5, max_length=254)
    password: str = Field(..., min_length=8, max_length=128)

    @field_validator("email")
    @classmethod
    def validate_email_format(cls, value: str) -> str:
        trimmed = value.strip().lower()
        if not EMAIL_REGEX.match(trimmed):
            raise ValueError("Enter a valid email address.")
        return trimmed

    @field_validator("password")
    @classmethod
    def validate_password_strength(cls, value: str) -> str:
        if not any(c.isalpha() for c in value) or not any(c.isdigit() for c in value):
            raise ValueError("Password must include at least one letter and one number.")
        return value


class VerifyEmailRequest(BaseModel):
    email: str = Field(..., min_length=5, max_length=254)
    token: str = Field(..., min_length=10, max_length=128)


class LoginRequest(BaseModel):
    email: str = Field(..., min_length=5, max_length=254)
    password: str = Field(..., min_length=8, max_length=128)


class ForgotPasswordRequest(BaseModel):
    email: str = Field(..., min_length=5, max_length=254)


class ResetPasswordRequest(BaseModel):
    email: str = Field(..., min_length=5, max_length=254)
    token: str = Field(..., min_length=10, max_length=128)
    new_password: str = Field(..., min_length=8, max_length=128)

    @field_validator("new_password")
    @classmethod
    def validate_new_password(cls, value: str) -> str:
        if not any(c.isalpha() for c in value) or not any(c.isdigit() for c in value):
            raise ValueError("Password must include at least one letter and one number.")
        return value


class AuthUserView(BaseModel):
    user_id: str
    email: str | None
    full_name: str
    email_verified: bool
    role: str
    auth_mode: str


class AuthModeResponse(BaseModel):
    auth_mode: str
    supabase_configured: bool
    postgres_configured: bool
    isolated_test_auth_enabled: bool
    jwt_algorithms: list[str]
    notice: str


def _ensure_isolated_test_auth(settings: Settings) -> None:
    if settings.effective_auth_mode != "isolated_test":
        raise AppError(
            message="Local test auth endpoints are disabled when Supabase Auth is active.",
            code="ISOLATED_AUTH_DISABLED",
            status_code=status.HTTP_403_FORBIDDEN,
        )


@router.get("/auth/mode", response_model=AuthModeResponse, summary="Inspect Active Auth Mode")
async def get_auth_mode(settings: Annotated[Settings, Depends(get_settings)]) -> AuthModeResponse:
    """Expose non-secret authentication configuration metadata."""
    mode = settings.effective_auth_mode
    return AuthModeResponse(
        auth_mode=mode,
        supabase_configured=settings.supabase_configured,
        postgres_configured=settings.postgres_configured,
        isolated_test_auth_enabled=(mode == "isolated_test"),
        jwt_algorithms=["RS256", "ES256", "EdDSA"],
        notice=(
            "Live Supabase Auth & JWKS verification active."
            if mode == "supabase"
            else "Isolated Local RSA-JWKS Test Auth active (Supabase cloud credentials not set)."
        ),
    )


@router.get("/auth/.well-known/jwks.json", summary="Isolated Test Public JWKS")
async def get_isolated_jwks(settings: Annotated[Settings, Depends(get_settings)]) -> dict[str, Any]:
    """Expose public RSA key JWK when running isolated dev/test asymmetric JWT verification."""
    _ensure_isolated_test_auth(settings)
    return get_isolated_key_manager().get_public_jwk_set()


@router.post(
    "/auth/register",
    status_code=status.HTTP_201_CREATED,
    summary="Register Student (Isolated Local Test Auth)",
    dependencies=[Depends(enforce_auth_rate_limit)],
)
async def register_student(
    payload: RegisterRequest,
    settings: Annotated[Settings, Depends(get_settings)],
    repo: Annotated[AuthAndAccountRepositoryPort, Depends(get_auth_repository)],
) -> dict[str, Any]:
    """Register an isolated dev/test student requiring email verification before login."""
    _ensure_isolated_test_auth(settings)
    sqlite_repo = _ensure_sqlite_isolated_repo(repo)
    user_id = str(uuid.uuid4())
    try:
        user, verification_token = sqlite_repo.create_test_user(
            user_id=user_id,
            email=payload.email,
            full_name=payload.full_name,
            password=payload.password,
        )
    except ValueError as exc:
        raise AppError(
            message="An account with this email address already exists.",
            code="EMAIL_ALREADY_EXISTS",
            status_code=status.HTTP_409_CONFLICT,
        ) from exc

    return {
        "user_id": user.user_id,
        "email": user.email,
        "full_name": user.full_name,
        "email_verified": False,
        "requires_email_verification": True,
        "verification_token_preview": verification_token,
        "message": (
            "Account created in isolated test mode. Verify your email token before signing in."
        ),
    }


@router.post(
    "/auth/verify-email",
    summary="Verify Email Token (Isolated Local Test Auth)",
    dependencies=[Depends(enforce_auth_rate_limit)],
)
async def verify_student_email(
    payload: VerifyEmailRequest,
    settings: Annotated[Settings, Depends(get_settings)],
    repo: Annotated[AuthAndAccountRepositoryPort, Depends(get_auth_repository)],
) -> dict[str, Any]:
    """Verify student email using the hashed verification token."""
    _ensure_isolated_test_auth(settings)
    sqlite_repo = _ensure_sqlite_isolated_repo(repo)
    ok = sqlite_repo.verify_test_user_email(email=payload.email, token=payload.token)
    if not ok:
        raise AppError(
            message="Invalid email or verification token.",
            code="INVALID_VERIFICATION_TOKEN",
            status_code=status.HTTP_400_BAD_REQUEST,
        )
    return {"verified": True, "message": "Email verified cleanly. You can now sign in."}


@router.post(
    "/auth/login",
    summary="Sign In with Email & Password (Isolated Local Test Auth)",
    dependencies=[Depends(enforce_auth_rate_limit)],
)
async def login_student(
    payload: LoginRequest,
    settings: Annotated[Settings, Depends(get_settings)],
    repo: Annotated[AuthAndAccountRepositoryPort, Depends(get_auth_repository)],
) -> dict[str, Any]:
    """Authenticate student credentials and return an RS256 signed JWT."""
    _ensure_isolated_test_auth(settings)
    sqlite_repo = _ensure_sqlite_isolated_repo(repo)
    user = sqlite_repo.get_test_user_by_email(payload.email)
    if user is None or not verify_secret(payload.password, user.password_hash):
        raise AppError(
            message="Invalid email or password.",
            code="INVALID_CREDENTIALS",
            status_code=status.HTTP_401_UNAUTHORIZED,
        )

    if not user.email_verified:
        raise AppError(
            message="Please verify your email address before signing in.",
            code="EMAIL_NOT_VERIFIED",
            status_code=status.HTTP_403_FORBIDDEN,
        )

    manager = get_isolated_key_manager()
    token, expires_in, _ = manager.issue_access_token(
        user_id=user.user_id,
        email=user.email,
        full_name=user.full_name,
        email_verified=True,
        issuer=settings.resolved_jwt_issuer,
        audience=settings.supabase_jwt_audience,
    )
    return {
        "access_token": token,
        "token_type": "bearer",
        "expires_in": expires_in,
        "user": {
            "user_id": user.user_id,
            "email": user.email,
            "full_name": user.full_name,
            "email_verified": True,
            "role": "authenticated",
            "auth_mode": "isolated_test",
        },
    }


@router.post(
    "/auth/forgot-password",
    summary="Request Password Reset (Isolated Local Test Auth)",
    dependencies=[Depends(enforce_auth_rate_limit)],
)
async def forgot_password(
    payload: ForgotPasswordRequest,
    settings: Annotated[Settings, Depends(get_settings)],
    repo: Annotated[AuthAndAccountRepositoryPort, Depends(get_auth_repository)],
) -> dict[str, Any]:
    """Generate a time-limited password reset token without leaking account existence in cloud."""
    _ensure_isolated_test_auth(settings)
    sqlite_repo = _ensure_sqlite_isolated_repo(repo)
    token = sqlite_repo.create_password_reset_token(payload.email)
    resp: dict[str, Any] = {
        "requested": True,
        "message": (
            "If an account exists for that email, a password reset token has been generated."
        ),
    }
    if token is not None:
        resp["reset_token_preview"] = token
    return resp


@router.post(
    "/auth/reset-password",
    summary="Complete Password Reset (Isolated Local Test Auth)",
    dependencies=[Depends(enforce_auth_rate_limit)],
)
async def reset_password(
    payload: ResetPasswordRequest,
    settings: Annotated[Settings, Depends(get_settings)],
    repo: Annotated[AuthAndAccountRepositoryPort, Depends(get_auth_repository)],
) -> dict[str, Any]:
    """Update student password using a valid non-expired reset token."""
    _ensure_isolated_test_auth(settings)
    sqlite_repo = _ensure_sqlite_isolated_repo(repo)
    ok = sqlite_repo.reset_password_with_token(
        email=payload.email,
        token=payload.token,
        new_password=payload.new_password,
    )
    if not ok:
        raise AppError(
            message="Invalid or expired password reset token.",
            code="INVALID_RESET_TOKEN",
            status_code=status.HTTP_400_BAD_REQUEST,
        )
    return {
        "reset": True,
        "message": "Password updated successfully. Sign in with your new password.",
    }


@router.post(
    "/auth/logout",
    summary="Revoke Active JWT on Logout",
    dependencies=[Depends(enforce_auth_rate_limit)],
)
async def logout_student(
    user: Annotated[AuthenticatedUser, Depends(require_authenticated_user)],
) -> dict[str, bool]:
    """Revoke current token JTI in isolated test auth mode."""
    get_isolated_key_manager().revoke_jti(user.jti)
    return {"logged_out": True}


@router.get("/auth/session", response_model=AuthUserView, summary="Verify Current Auth Session")
async def get_current_session(
    user: Annotated[AuthenticatedUser, Depends(require_authenticated_user)],
    settings: Annotated[Settings, Depends(get_settings)],
    repo: Annotated[AuthAndAccountRepositoryPort, Depends(get_auth_repository)],
) -> AuthUserView:
    """Return verified caller metadata derived from JWT claims."""
    prefs = repo.get_preferences(user.user_id)
    return AuthUserView(
        user_id=user.user_id,
        email=user.email,
        full_name=prefs.display_name or (user.email or "Student"),
        email_verified=user.email_verified,
        role=user.role,
        auth_mode=settings.effective_auth_mode,
    )
