"""Comprehensive tests for Phase 4 Skill Gap Analysis engine, endpoints, and security."""

import asyncio
from pathlib import Path

from app.api.v1.endpoints.assessments import _rate_limiter_cache, _repository_cache
from app.api.v1.endpoints.careers import _career_repository_cache
from app.api.v1.endpoints.skill_gaps import _skill_gap_repository_cache
from app.core.config import Settings
from app.data.career_catalog import CAREER_CATALOG
from app.data.question_bank import QUESTIONS_BY_ID
from app.main import create_app
from app.repositories.assessment_repository import SQLiteAssessmentRepository
from app.repositories.career_repository import SQLiteCareerRepository
from app.repositories.skill_gap_repository import SQLiteSkillGapRepository
from app.services.ai_provider import AIProviderError, AIRequestContext, AIResponsePayload
from app.services.skill_gap_service import SkillGapService
from fastapi.testclient import TestClient

CLIENT_A = "aaaa4444-1111-4111-8111-111111111111"
CLIENT_B = "bbbb4444-2222-4222-8222-222222222222"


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


def test_all_15_careers_support_gap_analysis_and_requirements(client: TestClient) -> None:
    """Every career in the 15-career catalog returns valid requirements and gap analysis."""
    for career in CAREER_CATALOG:
        req_res = client.get(
            f"/api/v1/skill-gaps/{career.id}/requirements",
            headers={"X-Client-ID": CLIENT_A},
        )
        assert req_res.status_code == 200
        assert len(req_res.json()["requirements"]) >= 3

        gap_res = client.get(
            f"/api/v1/skill-gaps/{career.id}",
            headers={"X-Client-ID": CLIENT_A},
        )
        assert gap_res.status_code == 200
        body = gap_res.json()
        assert body["career_id"] == career.id
        # No assessments taken yet -> unassessed skills must not be labeled verified_skill_gap
        assert body["counts_by_classification"]["verified_skill_gap"] == 0
        assert body["counts_by_classification"]["unassessed"] == len(body["skills"])


def test_framework_specific_uncertainty_not_masked_by_web_domain_score(
    client: TestClient,
) -> None:
    """100% Web Development score must NOT automatically certify React/Flutter mastery."""
    client.put(
        "/api/v1/profile",
        json={
            "department": "Computer Science",
            "academic_year": "Undergraduate (3rd Year)",
            "self_reported_skills": ["React"],
            "career_interests": ["Frontend & UI Engineering"],
            "preferred_roles": ["Frontend Developer"],
            "experience_level": "intermediate",
            "daily_learning_minutes": 60,
            "short_term_goal": "Master frontend architecture",
            "long_term_goal": "",
        },
        headers={"X-Client-ID": CLIENT_A},
    )
    _run_assessment(
        client,
        client_id=CLIENT_A,
        assessment_id="web_development",
        correct_flags=[True, True, True, True, True],
    )

    fe_gap = client.get(
        "/api/v1/skill-gaps/frontend_developer",
        headers={"X-Client-ID": CLIENT_A},
    ).json()
    skills_by_name = {s["skill"]: s for s in fe_gap["skills"]}

    # Non-framework web fundamentals ARE demonstrated strengths
    assert (
        skills_by_name["HTML, CSS & Responsive Layout"]["classification"]
        == "demonstrated_strength"
    )
    assert skills_by_name["JavaScript / TypeScript"]["classification"] == "demonstrated_strength"

    # Framework-specific React stays self_reported_unverified (domain score shown as context only)
    react_skill = skills_by_name["React & Component State"]
    assert react_skill["is_framework_specific"] is True
    assert react_skill["classification"] == "self_reported_unverified"
    assert react_skill["current_proficiency"] is None
    assert react_skill["domain_context_score"] == 100.0

    # Mobile Flutter/Kotlin without self-report stays unassessed (not confirmed strength or gap)
    mob_gap = client.get(
        "/api/v1/skill-gaps/mobile_app_developer",
        headers={"X-Client-ID": CLIENT_A},
    ).json()
    mob_skills = {s["skill"]: s for s in mob_gap["skills"]}
    assert (
        mob_skills["Mobile UI Frameworks (Flutter / SwiftUI / Kotlin)"]["classification"]
        == "unassessed"
    )


def test_strong_weak_identification_and_reassessment_dynamic_update(
    client: TestClient,
) -> None:
    """Failing Python creates verified gap; retaking with 5/5 resolves gap & updates history."""
    # Initial weak Python attempt (0/5) + strong Database attempt (5/5)
    _run_assessment(
        client,
        client_id=CLIENT_A,
        assessment_id="python_programming",
        correct_flags=[False, False, False, False, False],
    )
    _run_assessment(
        client,
        client_id=CLIENT_A,
        assessment_id="database_management",
        correct_flags=[True, True, True, True, True],
    )

    before = client.get(
        "/api/v1/skill-gaps/backend_developer",
        headers={"X-Client-ID": CLIENT_A},
    ).json()
    before_skills = {s["skill"]: s for s in before["skills"]}

    assert before_skills["Python / Server Programming"]["classification"] == "verified_skill_gap"
    assert before_skills["SQL & Relational Modeling"]["classification"] == "demonstrated_strength"
    assert before["counts_by_classification"]["verified_skill_gap"] >= 1
    assert before["learning_priorities"][0]["skill"] == "Python / Server Programming"
    assert before["learning_priorities"][0]["priority"] == "high"

    # Reassess Python with 5/5 correct -> average improves above 55/80
    _run_assessment(
        client,
        client_id=CLIENT_A,
        assessment_id="python_programming",
        correct_flags=[True, True, True, True, True],
    )

    after = client.get(
        "/api/v1/skill-gaps/backend_developer",
        headers={"X-Client-ID": CLIENT_A},
    ).json()
    after_skills = {s["skill"]: s for s in after["skills"]}
    assert after["career_preparation_progress"] > before["career_preparation_progress"]
    assert after_skills["Python / Server Programming"]["classification"] != "verified_skill_gap"

    hist = client.get(
        "/api/v1/skill-gaps/history/list",
        params={"career_id": "backend_developer"},
        headers={"X-Client-ID": CLIENT_A},
    ).json()
    assert len(hist["history"]) >= 2


def test_short_assessment_evidence_sufficiency_and_career_switching(
    client: TestClient,
) -> None:
    """Single-question attempt triggers uncertainty flag; switching careers updates target."""
    _run_assessment(
        client,
        client_id=CLIENT_A,
        assessment_id="python_programming",
        correct_flags=[True],
    )

    be_gap = client.get(
        "/api/v1/skill-gaps/backend_developer",
        headers={"X-Client-ID": CLIENT_A},
    ).json()
    py_entry = next(s for s in be_gap["skills"] if s["skill"] == "Python / Server Programming")
    assert py_entry["uncertainty_flag"] is True
    assert py_entry["classification"] == "developing_skill"

    # Switch to data_analyst (which does not require python_programming)
    da_gap = client.get(
        "/api/v1/skill-gaps/data_analyst",
        headers={"X-Client-ID": CLIENT_A},
    ).json()
    assert da_gap["career_id"] == "data_analyst"
    assert da_gap["assessment_evidence_coverage"] == 0.0

    prio_res = client.get(
        "/api/v1/skill-gaps/data_analyst/priorities",
        headers={"X-Client-ID": CLIENT_A},
    )
    assert prio_res.status_code == 200
    assert prio_res.json()["roadmap_handoff"]["target_career_id"] == "data_analyst"


def test_persistence_isolation_invalid_inputs_and_ai_fallback(tmp_path: Path) -> None:
    """Verify SQLite persistence across restarts, workspace isolation, 404/422, and AI fallback."""
    db_file = tmp_path / "gap_persist.db"
    settings = Settings(
        app_env="test",
        auth_mode="legacy_anonymous",
        database_path=str(db_file),
        rate_limit_per_minute=1000,
        log_level="WARNING",
        log_format="text",
    )

    _repository_cache.clear()
    _career_repository_cache.clear()
    _skill_gap_repository_cache.clear()
    _rate_limiter_cache.clear()

    app1 = create_app(settings=settings)
    with TestClient(app1) as c1:
        bad_id = c1.get(
            "/api/v1/skill-gaps/unknown_career_xyz",
            headers={"X-Client-ID": CLIENT_A},
        )
        assert bad_id.status_code == 404

        invalid_fmt = c1.get(
            "/api/v1/skill-gaps/BAD-CAPS!",
            headers={"X-Client-ID": CLIENT_A},
        )
        assert invalid_fmt.status_code == 422

        res = c1.post(
            "/api/v1/skill-gaps/ai_engineer/refresh",
            headers={"X-Client-ID": CLIENT_A},
        )
        assert res.status_code == 200

    _repository_cache.clear()
    _career_repository_cache.clear()
    _skill_gap_repository_cache.clear()
    app2 = create_app(settings=settings)
    with TestClient(app2) as c2:
        hist_a = c2.get(
            "/api/v1/skill-gaps/history/list",
            headers={"X-Client-ID": CLIENT_A},
        ).json()
        hist_b = c2.get(
            "/api/v1/skill-gaps/history/list",
            headers={"X-Client-ID": CLIENT_B},
        ).json()
        assert len(hist_a["history"]) == 1
        assert hist_b["history"] == []

    # Failing optional AI provider falls back cleanly
    class FailingAI:
        @property
        def provider_name(self) -> str:
            return "mock_failing"

        async def is_ready(self) -> bool:
            return True

        async def generate_structured(self, _ctx: AIRequestContext) -> AIResponsePayload:
            raise AIProviderError("timeout")

    service = SkillGapService(
        gap_repo=SQLiteSkillGapRepository(str(db_file)),
        career_repo=SQLiteCareerRepository(str(db_file)),
        assessment_repo=SQLiteAssessmentRepository(str(db_file)),
        ai_provider=FailingAI(),
    )
    fallback_resp = asyncio.run(
        service.recalculate_skill_gap(client_id=CLIENT_A, career_id="ai_engineer")
    )
    assert fallback_resp.explanation_engine == "rule_based_deterministic"
    assert fallback_resp.ai_provider_active is False
    assert "fallback" in fallback_resp.ai_provider_label.lower()
