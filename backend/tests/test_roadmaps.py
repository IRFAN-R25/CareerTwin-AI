"""Tests for Phase 5 Adaptive Learning Roadmap engine, endpoints, persistence, and AI fallback."""

import asyncio
from pathlib import Path

from app.api.v1.endpoints.assessments import _rate_limiter_cache, _repository_cache
from app.api.v1.endpoints.careers import _career_repository_cache
from app.api.v1.endpoints.roadmaps import _roadmap_repository_cache
from app.api.v1.endpoints.skill_gaps import _skill_gap_repository_cache
from app.core.config import Settings
from app.data.career_catalog import CAREER_CATALOG
from app.data.question_bank import QUESTIONS_BY_ID
from app.main import create_app
from app.repositories.assessment_repository import SQLiteAssessmentRepository
from app.repositories.career_repository import SQLiteCareerRepository
from app.repositories.roadmap_repository import SQLiteRoadmapRepository
from app.services.ai_provider import AIProviderError, AIRequestContext, AIResponsePayload
from app.services.roadmap_service import RoadmapService
from fastapi.testclient import TestClient

CLIENT_A = "aaaa5555-1111-4111-8111-111111111111"
CLIENT_B = "bbbb5555-2222-4222-8222-222222222222"


def _run_assessment(
    client: TestClient,
    *,
    client_id: str,
    assessment_id: str,
    correct_flags: list[bool],
) -> None:
    headers = {"X-Client-ID": client_id}
    start = client.post(
        "/api/v1/assessments/sessions",
        json={"assessment_id": assessment_id, "starting_level": "beginner"},
        headers=headers,
    ).json()
    session_id = start["session_id"]
    sess_headers = {"X-Client-ID": client_id, "X-Session-Token": start["session_token"]}
    current_q = start["first_question"]

    for idx, should_be_correct in enumerate(correct_flags):
        qid = current_q["question_id"]
        correct_idx = QUESTIONS_BY_ID[qid].correct_index
        chosen = correct_idx if should_be_correct else (correct_idx + 1) % 4
        ans = client.post(
            f"/api/v1/assessments/sessions/{session_id}/answer",
            json={"question_id": qid, "selected_index": chosen, "skipped": False},
            headers=sess_headers,
        ).json()
        if idx + 1 < len(correct_flags) and ans["next_question"]:
            current_q = ans["next_question"]

    comp = client.post(
        f"/api/v1/assessments/sessions/{session_id}/complete",
        headers=sess_headers,
    )
    assert comp.status_code == 200


def test_all_15_careers_generate_valid_weekly_roadmaps(client: TestClient) -> None:
    """Every supported career generates a structured weekly/daily roadmap without URL invention."""
    for career in CAREER_CATALOG:
        res = client.post(
            "/api/v1/roadmaps/generate",
            json={"career_id": career.id},
            headers={"X-Client-ID": CLIENT_A},
        )
        assert res.status_code == 200
        body = res.json()
        assert body["career_id"] == career.id
        assert body["total_tasks"] >= 2
        assert len(body["weeks"]) >= 1
        for week in body["weeks"]:
            for task in week["tasks"]:
                assert task["resource_guidance"]
                for guide in task["resource_guidance"]:
                    assert "http://" not in guide and "https://" not in guide


def test_roadmap_adapts_on_reassessment_preserving_completed_tasks(client: TestClient) -> None:
    """Weak initial score prioritizes remediation; high reassessment adapts & keeps done work."""
    headers = {"X-Client-ID": CLIENT_A}

    # Weak initial Python assessment -> Python skill gap is prioritized
    _run_assessment(
        client,
        client_id=CLIENT_A,
        assessment_id="python_programming",
        correct_flags=[False, False, False, False, False],
    )

    gen = client.post(
        "/api/v1/roadmaps/generate",
        json={"career_id": "backend_developer"},
        headers=headers,
    )
    assert gen.status_code == 200
    initial = gen.json()
    assert initial["version_number"] == 1
    assert initial["completed_tasks"] == 0

    all_initial_tasks = [t for w in initial["weeks"] for t in w["tasks"]]
    first_task = all_initial_tasks[0]

    # Mark first task completed
    toggled = client.post(
        f"/api/v1/roadmaps/tasks/{first_task['task_id']}",
        json={"completed": True, "career_id": "backend_developer"},
        headers=headers,
    )
    assert toggled.status_code == 200
    after_toggle = toggled.json()
    assert after_toggle["completed_tasks"] == 1
    assert after_toggle["completion_percentage"] > 0
    assert (
        after_toggle["estimated_remaining_minutes"]
        == initial["estimated_total_minutes"] - first_task["estimated_minutes"]
    )

    # Strong reassessment in Python -> assessment completion auto-adapts active roadmap
    _run_assessment(
        client,
        client_id=CLIENT_A,
        assessment_id="python_programming",
        correct_flags=[True, True, True, True, True],
    )

    adapted_res = client.get("/api/v1/roadmaps/current", headers=headers)
    assert adapted_res.status_code == 200
    adapted = adapted_res.json()
    assert adapted["version_number"] >= 2
    assert adapted["completed_tasks"] == 1
    adapted_tasks = {t["task_id"]: t for w in adapted["weeks"] for t in w["tasks"]}
    assert first_task["task_id"] in adapted_tasks
    assert adapted_tasks[first_task["task_id"]]["completed"] is True
    assert adapted_tasks[first_task["task_id"]]["preserved_from_previous"] is True
    assert any("Reduced basic repetition" in r for r in adapted["adaptation_reasons"])
    assert len(adapted["history"]) >= 2


def test_task_progress_persists_across_app_restart_and_isolates_workspaces(
    tmp_path: Path,
) -> None:
    """Roadmap & task completions persist across server restarts and do not leak across clients."""
    db_file = tmp_path / "persist_roadmap.db"
    settings = Settings(
        app_name="CareerTwin Persistence Test",
        app_version="0.7.0",
        app_env="test",
        auth_mode="legacy_anonymous",
        database_path=str(db_file),
        rate_limit_per_minute=1000,
    )

    _repository_cache.clear()
    _career_repository_cache.clear()
    _skill_gap_repository_cache.clear()
    _roadmap_repository_cache.clear()
    _rate_limiter_cache.clear()

    app1 = create_app(settings=settings)
    with TestClient(app1) as c1:
        gen = c1.post(
            "/api/v1/roadmaps/generate",
            json={"career_id": "ai_engineer"},
            headers={"X-Client-ID": CLIENT_A},
        ).json()
        first_task_id = gen["weeks"][0]["tasks"][0]["task_id"]
        c1.post(
            f"/api/v1/roadmaps/tasks/{first_task_id}",
            json={"completed": True, "career_id": "ai_engineer"},
            headers={"X-Client-ID": CLIENT_A},
        )

    _repository_cache.clear()
    _career_repository_cache.clear()
    _skill_gap_repository_cache.clear()
    _roadmap_repository_cache.clear()
    _rate_limiter_cache.clear()

    app2 = create_app(settings=settings)
    with TestClient(app2) as c2:
        res_a = c2.get("/api/v1/roadmaps/current", headers={"X-Client-ID": CLIENT_A})
        assert res_a.status_code == 200
        assert res_a.json()["completed_tasks"] == 1

        res_b = c2.get("/api/v1/roadmaps/current", headers={"X-Client-ID": CLIENT_B})
        assert res_b.status_code == 200
        assert res_b.json() is None


def test_invalid_inputs_and_ai_fallback(client: TestClient, tmp_path: Path) -> None:
    """Reject unknown careers/tasks and cleanly fall back if optional AI provider fails."""
    bad_gen = client.post(
        "/api/v1/roadmaps/generate",
        json={"career_id": "nonexistent_role"},
        headers={"X-Client-ID": CLIENT_A},
    )
    assert bad_gen.status_code == 404

    bad_task = client.post(
        "/api/v1/roadmaps/tasks/task_concept_deadbeef00",
        json={"completed": True},
        headers={"X-Client-ID": CLIENT_A},
    )
    assert bad_task.status_code == 404

    class FailingProvider:
        provider_name = "mock-failing-llm"

        async def is_ready(self) -> bool:
            return True

        async def generate_structured(self, context: AIRequestContext) -> AIResponsePayload:
            raise AIProviderError("Simulated timeout")

    db_file = str(tmp_path / "ai_fallback.db")
    service = RoadmapService(
        roadmap_repo=SQLiteRoadmapRepository(db_file),
        career_repo=SQLiteCareerRepository(db_file),
        assessment_repo=SQLiteAssessmentRepository(db_file),
        ai_provider=FailingProvider(),
    )
    result = asyncio.run(
        service.generate_roadmap(client_id=CLIENT_A, career_id="software_engineer")
    )
    assert result.ai_provider_active is False
    assert result.explanation_engine == "rule_based_deterministic"
    assert "fallback" in result.ai_provider_label.lower()
