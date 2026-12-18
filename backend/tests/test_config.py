"""Tests for configuration validation and CORS allowlist enforcement."""

import asyncio

import pytest
from app.core.config import Settings
from app.services.ai_provider import AIRequestContext, UnconfiguredAIProvider
from fastapi.testclient import TestClient
from pydantic import ValidationError


def test_settings_rejects_wildcard_cors() -> None:
    """CORS_ORIGINS must never allow wildcard '*'."""
    with pytest.raises(ValidationError):
        Settings(cors_origins="*")


def test_settings_rejects_empty_cors() -> None:
    """CORS_ORIGINS must contain at least one explicit origin."""
    with pytest.raises(ValidationError):
        Settings(cors_origins="   ")


def test_cors_allows_configured_origin_and_blocks_unknown(client: TestClient) -> None:
    """Allowed origin receives CORS header; unknown origin does not."""
    allowed = client.get("/api/v1/health", headers={"Origin": "http://localhost:5173"})
    assert allowed.status_code == 200
    assert allowed.headers.get("access-control-allow-origin") == "http://localhost:5173"

    blocked = client.get("/api/v1/health", headers={"Origin": "https://evil.example.com"})
    assert blocked.status_code == 200
    assert blocked.headers.get("access-control-allow-origin") is None


def test_unconfigured_ai_provider_raises_not_implemented() -> None:
    """Phase 1 AI provider stub must not fabricate AI outputs."""
    provider = UnconfiguredAIProvider()
    assert provider.provider_name == "none"
    assert asyncio.run(provider.is_ready()) is False
    with pytest.raises(NotImplementedError):
        asyncio.run(
            provider.generate_structured(
                AIRequestContext(task_type="career_match", prompt_version="v1", parameters={})
            )
        )
