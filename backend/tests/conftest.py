"""Shared pytest fixtures for CareerTwin AI backend tests."""

from collections.abc import Generator
from pathlib import Path

import pytest
from app.api.v1.dependencies_ai import (
    _ai_breaker_cache,
    _ai_project_quota_cache,
    _ai_rate_limiter_cache,
    _ai_repository_cache,
)
from app.api.v1.endpoints.assessments import _rate_limiter_cache, _repository_cache
from app.api.v1.endpoints.auth import _auth_rate_limiter_cache, _auth_repo_cache
from app.api.v1.endpoints.careers import _career_repository_cache
from app.api.v1.endpoints.interviews import _interview_repository_cache
from app.api.v1.endpoints.resumes import _resume_repository_cache
from app.api.v1.endpoints.roadmaps import _roadmap_repository_cache
from app.api.v1.endpoints.skill_gaps import _skill_gap_repository_cache
from app.core.config import Settings
from app.main import create_app
from fastapi.testclient import TestClient


@pytest.fixture(autouse=True, scope="session")
def _isolate_tests_from_dotenv() -> Generator[None, None, None]:
    """Ensure local unit tests never load developer .env credentials from disk."""
    original_env_file = Settings.model_config.get("env_file")
    Settings.model_config["env_file"] = None
    try:
        yield
    finally:
        Settings.model_config["env_file"] = original_env_file


@pytest.fixture
def test_settings(tmp_path: Path) -> Settings:
    """Provide isolated test settings with a per-test SQLite database for Phase 1-6 suites."""
    db_file = tmp_path / "test_careertwin.db"
    return Settings(
        app_name="CareerTwin AI Test API",
        app_version="0.10.1",
        app_env="test",
        auth_mode="legacy_anonymous",
        cors_origins="http://localhost:5173,http://127.0.0.1:5173",
        database_path=str(db_file),
        rate_limit_per_minute=1000,
        log_level="WARNING",
        log_format="text",
    )


@pytest.fixture
def client(test_settings: Settings) -> Generator[TestClient, None, None]:
    """Provide a FastAPI TestClient wired with isolated test settings and clean caches."""
    _repository_cache.clear()
    _career_repository_cache.clear()
    _skill_gap_repository_cache.clear()
    _roadmap_repository_cache.clear()
    _interview_repository_cache.clear()
    _resume_repository_cache.clear()
    _auth_repo_cache.clear()
    _auth_rate_limiter_cache.clear()
    _rate_limiter_cache.clear()
    _ai_repository_cache.clear()
    _ai_breaker_cache.clear()
    _ai_project_quota_cache.clear()
    _ai_rate_limiter_cache.clear()
    app = create_app(settings=test_settings)
    with TestClient(app) as test_client:
        yield test_client
    _repository_cache.clear()
    _career_repository_cache.clear()
    _skill_gap_repository_cache.clear()
    _roadmap_repository_cache.clear()
    _interview_repository_cache.clear()
    _resume_repository_cache.clear()
    _auth_repo_cache.clear()
    _auth_rate_limiter_cache.clear()
    _rate_limiter_cache.clear()
    _ai_repository_cache.clear()
    _ai_breaker_cache.clear()
    _ai_project_quota_cache.clear()
    _ai_rate_limiter_cache.clear()
