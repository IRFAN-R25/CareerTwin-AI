"""Phase 11.3 Gemini AI integration unit tests: config, schemas, retries, quotas & fallback."""

import asyncio
import json
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import httpx
from app.core.config import Settings
from app.repositories.ai_repository import SQLiteAIRepository
from app.repositories.postgres_repositories import _coerce_iso_ts
from app.services.ai_provider import (
    SCHEMA_BY_TASK,
    AIOrchestrator,
    AIProviderError,
    AIRequestContext,
    CircuitBreakerState,
    ConfigurableHTTPProvider,
    MentorChatAIOutput,
    ProjectQuotaTracker,
    _pydantic_to_gemini_schema,
    build_ai_provider,
)

STUDENT_A = "aaaa1111-1111-4111-8111-111111111111"


def _gemini_settings(tmp_path: Path, **overrides: Any) -> Settings:
    params: dict[str, Any] = {
        "app_env": "test",
        "auth_mode": "isolated_test",
        "database_path": str(tmp_path / "gemini_test.db"),
        "ai_provider": "gemini",
        "gemini_api_key": "test-gemini-placeholder-key",
    }
    params.update(overrides)
    return Settings(**params)


def test_gemini_settings_model_resolution_and_free_tier_defaults(tmp_path: Path) -> None:
    """Verify GEMINI_MODEL defaults, alternative model selection, and fail-safe key handling."""
    default_s = _gemini_settings(tmp_path)
    assert default_s.effective_ai_provider == "gemini"
    assert default_s.effective_ai_model == "gemini-3.5-flash-lite"
    assert default_s.ai_project_rpm_limit == 15
    assert default_s.ai_project_tpm_limit == 250_000
    assert default_s.ai_project_rpd_limit == 500

    alt_s = _gemini_settings(tmp_path, gemini_model="gemini-3.1-flash-lite")
    provider = build_ai_provider(alt_s)
    assert provider.provider_name == "gemini"
    assert provider.model_name == "gemini-3.1-flash-lite"
    assert provider.is_simulated is False

    legacy_mock_ignored = _gemini_settings(
        tmp_path, ai_model="careertwin-simulated-mock-v1", gemini_model=""
    )
    assert legacy_mock_ignored.effective_ai_model == "gemini-3.5-flash-lite"

    no_key_s = _gemini_settings(tmp_path, gemini_api_key="", ai_api_key="")
    assert no_key_s.effective_ai_provider == "none"
    assert build_ai_provider(no_key_s).provider_name == "none"
    assert "test-gemini-placeholder-key" not in repr(default_s)


def test_gemini_openapi_schema_conversion_for_all_tasks() -> None:
    """Verify all 6 CareerTwin task schemas convert cleanly without $ref or $defs."""
    for task_name, schema_cls in SCHEMA_BY_TASK.items():
        converted = _pydantic_to_gemini_schema(schema_cls)
        serialized = json.dumps(converted)
        assert "$ref" not in serialized, f"{task_name} left unresolved $ref"
        assert "$defs" not in serialized, f"{task_name} left $defs"
        assert converted["type"] == "OBJECT"
        assert "properties" in converted


def test_gemini_http_dispatch_headers_structured_schema_and_retry_rules(
    monkeypatch: Any,
) -> None:
    """Verify x-goog-api-key header, responseSchema payload, and 429 vs 400 retry behavior."""
    captured: list[dict[str, Any]] = []
    attempt_counter = 0

    class FakeResponse:
        def __init__(self, status_code: int, payload: dict[str, Any]) -> None:
            self.status_code = status_code
            self._payload = payload
            self.request = httpx.Request("POST", "https://example.invalid")

        def raise_for_status(self) -> None:
            if self.status_code >= 400:
                raise httpx.HTTPStatusError(
                    f"HTTP {self.status_code}",
                    request=self.request,
                    response=self,  # type: ignore[arg-type]
                )

        def json(self) -> dict[str, Any]:
            return self._payload

    class FakeAsyncClient:
        def __init__(self, *args: Any, **kwargs: Any) -> None:
            return None

        async def __aenter__(self) -> "FakeAsyncClient":
            return self

        async def __aexit__(self, *args: Any) -> None:
            return None

        async def post(self, url: str, headers: dict[str, str], json: dict[str, Any]) -> Any:
            nonlocal attempt_counter
            attempt_counter += 1
            captured.append({"url": url, "headers": headers, "json": json})
            if attempt_counter == 1:
                return FakeResponse(429, {"error": {"message": "rate limit"}})
            return FakeResponse(
                200,
                {
                    "candidates": [
                        {
                            "content": {
                                "parts": [
                                    {
                                        "text": (
                                            "```json\n"
                                            '{"reply": "Focus on Python tests today.", '
                                            '"suggested_follow_ups": ["Next step?"], '
                                            '"cited_evidence_ids": ["evidence:rec:ai_engineer"], '
                                            '"limitations": "Grounded on workspace records."}\n'
                                            "```"
                                        )
                                    }
                                ]
                            }
                        }
                    ],
                    "usageMetadata": {
                        "promptTokenCount": 140,
                        "candidatesTokenCount": 42,
                    },
                },
            )

    monkeypatch.setattr(httpx, "AsyncClient", FakeAsyncClient)

    provider = ConfigurableHTTPProvider(
        provider="gemini",
        model="gemini-3.5-flash-lite",
        api_key="test-key-secret",
        timeout_seconds=5.0,
        retry_limit=1,
    )
    res = asyncio.run(
        provider.generate_structured(
            AIRequestContext(
                task_type="career_mentor_chat",
                prompt_version="v2",
                parameters={"user_message": "What should I study?"},
            )
        )
    )
    assert attempt_counter == 2
    assert res.provider == "gemini"
    assert res.model == "gemini-3.5-flash-lite"
    assert res.input_tokens == 140 and res.output_tokens == 42
    assert res.content["reply"] == "Focus on Python tests today."

    req_info = captured[0]
    assert req_info["url"].endswith("/models/gemini-3.5-flash-lite:generateContent")
    assert "test-key-secret" not in req_info["url"]
    assert req_info["headers"]["x-goog-api-key"] == "test-key-secret"
    gen_cfg = req_info["json"]["generationConfig"]
    assert gen_cfg["responseMimeType"] == "application/json"
    assert gen_cfg["responseSchema"]["type"] == "OBJECT"

    # Non-retryable 400 error must NOT burn retry attempts or expose secrets
    attempt_counter = 0

    class BadRequestClient(FakeAsyncClient):
        async def post(self, url: str, headers: dict[str, str], json: dict[str, Any]) -> Any:
            nonlocal attempt_counter
            attempt_counter += 1
            return FakeResponse(400, {"error": {"message": "bad argument"}})

    monkeypatch.setattr(httpx, "AsyncClient", BadRequestClient)
    try:
        asyncio.run(
            provider.generate_structured(
                AIRequestContext(
                    task_type="career_mentor_chat",
                    prompt_version="v2",
                    parameters={"user_message": "hi"},
                )
            )
        )
        raise AssertionError("Expected AIProviderError on HTTP 400")
    except AIProviderError as exc:
        assert attempt_counter == 1
        assert "test-key-secret" not in str(exc)


def test_project_quota_enforces_free_tier_limits_and_mock_fallback_label(
    tmp_path: Path,
) -> None:
    """Verify 15 RPM / 250K TPM / 500 RPD quota tracking and clearly labelled fallback."""
    tracker = ProjectQuotaTracker(rpm_limit=2, tpm_limit=2000, rpd_limit=3)
    ok1, _ = tracker.check_and_reserve(estimated_tokens=900, utc_day="2026-12-19")
    ok2, _ = tracker.check_and_reserve(estimated_tokens=900, utc_day="2026-12-19")
    ok3, reason_rpm = tracker.check_and_reserve(estimated_tokens=100, utc_day="2026-12-19")
    assert ok1 is True and ok2 is True and ok3 is False
    assert reason_rpm is not None and "RPM" in reason_rpm

    tpm_tracker = ProjectQuotaTracker(rpm_limit=15, tpm_limit=1500, rpd_limit=500)
    assert tpm_tracker.check_and_reserve(estimated_tokens=1200, utc_day="2026-12-19")[0] is True
    ok_tpm, reason_tpm = tpm_tracker.check_and_reserve(
        estimated_tokens=500, utc_day="2026-12-19"
    )
    assert ok_tpm is False and reason_tpm is not None and "TPM" in reason_tpm

    rpd_tracker = ProjectQuotaTracker(rpm_limit=15, tpm_limit=250_000, rpd_limit=1)
    assert rpd_tracker.check_and_reserve(estimated_tokens=200, utc_day="2026-12-19")[0] is True
    ok_rpd, reason_rpd = rpd_tracker.check_and_reserve(
        estimated_tokens=200, utc_day="2026-12-19"
    )
    assert ok_rpd is False and reason_rpd is not None and "RPD" in reason_rpd

    # Optional explicitly labelled mock fallback when live provider fails
    settings = _gemini_settings(tmp_path, ai_fallback_to_mock=True)
    ai_repo = SQLiteAIRepository(settings.database_path)
    failing_provider = ConfigurableHTTPProvider(
        provider="gemini",
        model="gemini-3.5-flash-lite",
        api_key="test-key",
        retry_limit=0,
    )

    async def _fail(_sys: str, _usr: str) -> tuple[str, int | None, int | None]:
        raise httpx.ReadTimeout("simulated timeout")

    failing_provider._dispatch_request = _fail  # type: ignore[method-assign]
    orch = AIOrchestrator(
        provider=failing_provider,
        settings=settings,
        ai_repo=ai_repo,
        circuit_breaker=CircuitBreakerState(failure_threshold=3),
    )
    mode, out, fallback, notice = asyncio.run(
        orch.execute_grounded(
            user_id=STUDENT_A,
            context=AIRequestContext(
                task_type="career_mentor_chat",
                prompt_version="v2",
                parameters={"user_message": "What should I study today?"},
            ),
            schema_cls=MentorChatAIOutput,
        )
    )
    assert mode == "simulated_mock"
    assert fallback is True
    assert out is not None and "[Simulated AI]" in out.reply
    assert notice is not None and "[Simulated Fallback]" in notice


def test_coerce_iso_ts_normalizes_postgres_datetime() -> None:
    """Verify PostgreSQL TIMESTAMPTZ datetimes normalize cleanly to ISO-8601 strings."""
    dt = datetime(2026, 12, 19, 16, 30, 0, tzinfo=UTC)
    assert _coerce_iso_ts(dt) == "2026-12-19T16:30:00+00:00"
    assert "T" in _coerce_iso_ts(dt)
