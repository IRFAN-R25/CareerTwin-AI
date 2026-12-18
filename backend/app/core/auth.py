"""Asymmetric JWT verification (Supabase JWKS & isolated test JWKS) and actor guards."""

import json
import re
import uuid
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from typing import Annotated, Any, Literal

import jwt
from cryptography.hazmat.primitives.asymmetric import rsa
from fastapi import Depends, Header, status
from jwt import PyJWKClient
from jwt.exceptions import InvalidTokenError, PyJWKClientError

from app.core.config import Settings, get_settings
from app.core.exceptions import AppError

UUID_PATTERN = re.compile(
    r"^[0-9a-fA-F]{8}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{12}$"
)
CLIENT_ID_PATTERN = re.compile(r"^[a-fA-F0-9-]{8,64}$")
ALLOWED_ASYMMETRIC_ALGORITHMS = ("RS256", "ES256", "EdDSA")


@dataclass(frozen=True)
class AuthenticatedUser:
    """Verified caller identity derived strictly from validated JWT claims."""

    user_id: str
    email: str | None
    role: str
    email_verified: bool
    jti: str | None
    auth_source: Literal["supabase_jwks", "isolated_test_jwks", "legacy_test_header"]
    access_token: str | None = None


class IsolatedTestKeyManager:
    """Process-local RSA-2048 keypair used ONLY in dev/test when Supabase URL is absent."""

    def __init__(self) -> None:
        self._private_key = rsa.generate_private_key(public_exponent=65537, key_size=2048)
        self._public_key = self._private_key.public_key()
        self._kid = "careertwin-isolated-rsa-v1"
        self._revoked_jtis: set[str] = set()

    @property
    def kid(self) -> str:
        return self._kid

    def get_public_jwk_set(self) -> dict[str, Any]:
        """Return standard RFC 7517 JWKS containing ONLY the public RSA key."""
        jwk_dict = json.loads(jwt.algorithms.RSAAlgorithm.to_jwk(self._public_key))
        jwk_dict["kid"] = self._kid
        jwk_dict["use"] = "sig"
        jwk_dict["alg"] = "RS256"
        return {"keys": [jwk_dict]}

    def issue_access_token(
        self,
        *,
        user_id: str,
        email: str,
        full_name: str,
        email_verified: bool,
        issuer: str,
        audience: str,
        expires_minutes: int = 60,
        role: str = "authenticated",
    ) -> tuple[str, int, str]:
        """Mint an RS256 JWT matching Supabase claim structure for isolated local testing."""
        now = datetime.now(UTC)
        exp_dt = now + timedelta(minutes=expires_minutes)
        jti = str(uuid.uuid4())
        payload = {
            "iss": issuer,
            "sub": user_id,
            "aud": audience,
            "exp": int(exp_dt.timestamp()),
            "nbf": int(now.timestamp()),
            "iat": int(now.timestamp()),
            "jti": jti,
            "role": role,
            "email": email,
            "email_verified": email_verified,
            "user_metadata": {"full_name": full_name},
        }
        token = jwt.encode(
            payload,
            self._private_key,
            algorithm="RS256",
            headers={"kid": self._kid},
        )
        return token, expires_minutes * 60, jti

    def verify_with_local_public_key(
        self,
        token: str,
        *,
        expected_issuer: str,
        expected_audience: str,
    ) -> dict[str, Any]:
        """Verify token signature & standard claims strictly with the public RSA key."""
        claims = jwt.decode(
            token,
            self._public_key,
            algorithms=["RS256"],
            audience=expected_audience,
            issuer=expected_issuer,
            options={
                "require": ["exp", "sub", "iss", "aud"],
                "verify_signature": True,
                "verify_exp": True,
                "verify_nbf": True,
                "verify_iss": True,
                "verify_aud": True,
            },
        )
        jti = claims.get("jti")
        if jti and str(jti) in self._revoked_jtis:
            raise InvalidTokenError("Token has been revoked on logout.")
        return claims

    def revoke_jti(self, jti: str | None) -> None:
        if jti:
            self._revoked_jtis.add(jti)


_isolated_key_manager: IsolatedTestKeyManager | None = None
_jwks_client_cache: dict[str, PyJWKClient] = {}


def get_isolated_key_manager() -> IsolatedTestKeyManager:
    """Return process singleton RSA keypair manager for isolated dev/test verification."""
    global _isolated_key_manager
    if _isolated_key_manager is None:
        _isolated_key_manager = IsolatedTestKeyManager()
    return _isolated_key_manager


def _get_supabase_jwk_client(jwks_url: str) -> PyJWKClient:
    client = _jwks_client_cache.get(jwks_url)
    if client is None:
        client = PyJWKClient(jwks_url, cache_keys=True, lifespan=300)
        _jwks_client_cache[jwks_url] = client
    return client


def _extract_bearer_token(authorization: str | None) -> str:
    if not authorization:
        raise AppError(
            message="Authentication credentials are required.",
            code="UNAUTHORIZED",
            status_code=status.HTTP_401_UNAUTHORIZED,
        )
    parts = authorization.strip().split(" ", 1)
    if len(parts) != 2 or parts[0].lower() != "bearer" or not parts[1].strip():
        raise AppError(
            message="Authorization header must use Bearer token format.",
            code="INVALID_AUTH_HEADER",
            status_code=status.HTTP_401_UNAUTHORIZED,
        )
    return parts[1].strip()


def verify_jwt_claims(
    token: str,
    *,
    settings: Settings,
    custom_jwk_client: Any = None,
) -> AuthenticatedUser:
    """Cryptographically verify Bearer JWT against Supabase JWKS or isolated RSA JWKS."""
    mode = settings.effective_auth_mode
    try:
        unverified_header = jwt.get_unverified_header(token)
        alg = str(unverified_header.get("alg", ""))
        if alg not in ALLOWED_ASYMMETRIC_ALGORITHMS:
            raise InvalidTokenError("Unsupported or insecure JWT signing algorithm.")

        if mode == "supabase":
            jwks_url = settings.resolved_jwks_url
            if not jwks_url:
                raise AppError(
                    message="Supabase JWKS endpoint is not configured.",
                    code="AUTH_NOT_CONFIGURED",
                    status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
                )
            jwk_client = custom_jwk_client or _get_supabase_jwk_client(jwks_url)
            signing_key = jwk_client.get_signing_key_from_jwt(token)
            claims: dict[str, Any] = jwt.decode(
                token,
                signing_key.key,
                algorithms=list(ALLOWED_ASYMMETRIC_ALGORITHMS),
                audience=settings.supabase_jwt_audience,
                issuer=settings.resolved_jwt_issuer,
                options={
                    "require": ["exp", "sub", "iss", "aud"],
                    "verify_signature": True,
                    "verify_exp": True,
                    "verify_nbf": True,
                    "verify_iss": True,
                    "verify_aud": True,
                },
            )
            auth_source: Literal["supabase_jwks", "isolated_test_jwks"] = "supabase_jwks"
        elif mode == "isolated_test":
            manager = get_isolated_key_manager()
            claims = manager.verify_with_local_public_key(
                token,
                expected_issuer=settings.resolved_jwt_issuer,
                expected_audience=settings.supabase_jwt_audience,
            )
            auth_source = "isolated_test_jwks"
        else:
            raise InvalidTokenError("JWT verification requested outside authenticated mode.")
    except AppError:
        raise
    except (InvalidTokenError, PyJWKClientError, ValueError) as exc:
        raise AppError(
            message="Invalid, expired, or unauthorized authentication token.",
            code="INVALID_TOKEN",
            status_code=status.HTTP_401_UNAUTHORIZED,
        ) from exc

    sub = str(claims.get("sub", "")).strip()
    if not UUID_PATTERN.match(sub):
        raise AppError(
            message="Token subject claim is missing or invalid.",
            code="INVALID_TOKEN_SUBJECT",
            status_code=status.HTTP_401_UNAUTHORIZED,
        )

    role = str(claims.get("role", "")).strip()
    if role != "authenticated":
        raise AppError(
            message="Authenticated student role is required.",
            code="FORBIDDEN_ROLE",
            status_code=status.HTTP_403_FORBIDDEN,
        )

    email = str(claims["email"]).strip() if claims.get("email") else None
    email_verified = bool(
        claims.get("email_verified")
        or (claims.get("user_metadata") or {}).get("email_verified")
    )
    jti = str(claims["jti"]) if claims.get("jti") else None

    return AuthenticatedUser(
        user_id=sub,
        email=email,
        role=role,
        email_verified=email_verified,
        jti=jti,
        auth_source=auth_source,
        access_token=token,
    )


def require_authenticated_user(
    settings: Annotated[Settings, Depends(get_settings)],
    authorization: Annotated[str | None, Header(alias="Authorization")] = None,
    x_client_id: Annotated[str | None, Header(alias="X-Client-ID")] = None,
) -> AuthenticatedUser:
    """Resolve authenticated caller from verified JWT; never trust X-Client-ID in auth mode."""
    mode = settings.effective_auth_mode
    if mode == "legacy_anonymous":
        if not x_client_id or not CLIENT_ID_PATTERN.match(x_client_id.strip()):
            raise AppError(
                message="Valid X-Client-ID header (UUID format) is required.",
                code="INVALID_CLIENT_ID",
                status_code=status.HTTP_400_BAD_REQUEST,
            )
        return AuthenticatedUser(
            user_id=x_client_id.strip(),
            email=None,
            role="legacy_anonymous",
            email_verified=False,
            jti=None,
            auth_source="legacy_test_header",
        )

    token = _extract_bearer_token(authorization)
    return verify_jwt_claims(token, settings=settings)


def require_authenticated_user_id(
    user: Annotated[AuthenticatedUser, Depends(require_authenticated_user)],
) -> str:
    """Return authoritative verified user_id (sub claim) for repository scoping."""
    return user.user_id
