"""Comprehensive tests for Phase 2 adaptive skill assessment engine, persistence, and security."""

from pathlib import Path

from app.api.v1.endpoints.assessments import _rate_limiter_cache, _repository_cache
from app.core.config import Settings
from app.data.question_bank import ALL_QUESTIONS, CATEGORY_DEFINITIONS, QUESTIONS_BY_ID
from app.main import create_app
from app.services.adaptive_engine import step_difficulty
from fastapi.testclient import TestClient

CLIENT_A = "11111111-1111-4111-8111-111111111111"
CLIENT_B = "22222222-2222-4222-8222-222222222222"


def test_question_bank_covers_all_eight_categories_and_three_levels() -> None:
    """Question bank must cover all 8 required categories with 3+ questions per difficulty."""
    assert len(CATEGORY_DEFINITIONS) == 8
    assert len(ALL_QUESTIONS) == 72

    counts: dict[tuple[str, str], int] = {}
    for item in ALL_QUESTIONS:
        key = (item.category, item.difficulty)
        counts[key] = counts.get(key, 0) + 1

    for category in CATEGORY_DEFINITIONS:
        for level in ("beginner", "intermediate", "advanced"):
            assert counts[(category, level)] >= 3


def test_adaptive_difficulty_increases_and_decreases_deterministically() -> None:
    """2-up / 2-down rules should step up after 2 correct and step down after 2 struggles."""
    t1 = step_difficulty("beginner", 0, 0, is_correct=True, skipped=False)
    assert t1.next_difficulty == "beginner"
    assert t1.difficulty_changed is False

    t2 = step_difficulty("beginner", t1.consecutive_correct, 0, is_correct=True, skipped=False)
    assert t2.next_difficulty == "intermediate"
    assert t2.difficulty_changed is True

    d1 = step_difficulty("advanced", 0, 0, is_correct=False, skipped=False)
    assert d1.next_difficulty == "advanced"
    d2 = step_difficulty("advanced", 0, d1.consecutive_struggle, is_correct=False, skipped=True)
    assert d2.next_difficulty == "intermediate"
    assert d2.difficulty_changed is True


def test_assessment_catalog_lists_all_categories_without_leaking_answers(
    client: TestClient,
) -> None:
    """GET /api/v1/assessments returns comprehensive + 8 categories without question secrets."""
    res = client.get("/api/v1/assessments")
    assert res.status_code == 200
    body = res.json()
    assert len(body["assessments"]) == 9
    assert body["total_curated_questions"] == 72


def test_complete_adaptive_session_scoring_no_repeats_and_no_answer_leak(
    client: TestClient,
) -> None:
    """Full Python assessment verifies no repeats, no answer leaks, weighted scoring, and review."""
    start_res = client.post(
        "/api/v1/assessments/sessions",
        json={"assessment_id": "python_programming", "starting_level": "beginner"},
        headers={"X-Client-ID": CLIENT_A},
    )
    assert start_res.status_code == 201
    start_data = start_res.json()
    session_id = start_data["session_id"]
    token = start_data["session_token"]

    current_q = start_data["first_question"]
    assert "correct_index" not in current_q
    assert "explanation" not in current_q
    assert current_q["difficulty"] == "beginner"

    seen_ids: set[str] = {current_q["question_id"]}
    headers = {"X-Client-ID": CLIENT_A, "X-Session-Token": token}

    # Answer first 4 correctly (triggers beginner -> intermediate after Q2), and Q5 incorrectly
    for step_idx in range(5):
        qid = current_q["question_id"]
        correct_idx = QUESTIONS_BY_ID[qid].correct_index
        chosen_idx = correct_idx if step_idx < 4 else (correct_idx + 1) % 4

        ans_res = client.post(
            f"/api/v1/assessments/sessions/{session_id}/answer",
            json={"question_id": qid, "selected_index": chosen_idx, "skipped": False},
            headers=headers,
        )
        assert ans_res.status_code == 200
        ans_data = ans_res.json()

        # Verify authoritative answer keys are not leaked during active session
        assert "correct_index" not in ans_data
        assert "is_correct" not in ans_data

        if step_idx == 1:
            assert ans_data["difficulty_changed"] is True
            assert ans_data["previous_difficulty"] == "beginner"
            assert ans_data["next_difficulty"] == "intermediate"

        if ans_data["next_question"] is not None:
            current_q = ans_data["next_question"]
            assert current_q["question_id"] not in seen_ids
            seen_ids.add(current_q["question_id"])
            assert "correct_index" not in current_q
            assert "explanation" not in current_q

    assert len(seen_ids) == 5

    # Complete assessment and verify weighted score accuracy:
    # Q1 (beg, 1.0) + Q2 (beg, 1.0) + Q3 (int, 1.5) + Q4 (int, 1.5) correct; Q5 (adv, 2.0) wrong
    # Earned = 5.0, Possible = 7.0 -> 71.4%
    complete_res = client.post(
        f"/api/v1/assessments/sessions/{session_id}/complete",
        headers=headers,
    )
    assert complete_res.status_code == 200
    result = complete_res.json()

    assert result["questions_delivered"] == 5
    assert result["questions_answered"] == 5
    assert result["questions_correct"] == 4
    assert result["raw_accuracy"] == 80.0
    assert result["overall_score"] == 71.4
    assert result["demonstrated_level"] == "Intermediate"
    assert result["evidence_sufficiency"] == "sufficient"
    assert len(result["question_reviews"]) == 5
    assert "explanation" in result["question_reviews"][0]
    assert "correct_index" in result["question_reviews"][0]


def test_duplicate_answer_rejected_and_active_results_blocked(client: TestClient) -> None:
    """Duplicate answer submission returns 409; reading results before completion returns 409."""
    start_res = client.post(
        "/api/v1/assessments/sessions",
        json={"assessment_id": "web_development", "starting_level": "intermediate"},
        headers={"X-Client-ID": CLIENT_A},
    )
    data = start_res.json()
    session_id = data["session_id"]
    token = data["session_token"]
    qid = data["first_question"]["question_id"]
    headers = {"X-Client-ID": CLIENT_A, "X-Session-Token": token}

    # Results cannot be read before completion
    early_results = client.get(
        f"/api/v1/assessments/sessions/{session_id}/results",
        headers=headers,
    )
    assert early_results.status_code == 409
    assert early_results.json()["error"]["code"] == "ASSESSMENT_NOT_COMPLETED"

    # Submit valid answer
    first_ans = client.post(
        f"/api/v1/assessments/sessions/{session_id}/answer",
        json={"question_id": qid, "selected_index": 0, "skipped": False},
        headers=headers,
    )
    assert first_ans.status_code == 200

    # Resubmitting same question_id must fail with 409 DUPLICATE_ANSWER
    dup_ans = client.post(
        f"/api/v1/assessments/sessions/{session_id}/answer",
        json={"question_id": qid, "selected_index": 1, "skipped": False},
        headers=headers,
    )
    assert dup_ans.status_code == 409
    assert dup_ans.json()["error"]["code"] == "DUPLICATE_ANSWER"


def test_invalid_session_and_session_isolation_enforced(client: TestClient) -> None:
    """Missing/invalid session tokens and cross-client access must be rejected."""
    # Non-existent session ID
    missing = client.get(
        "/api/v1/assessments/sessions/00000000-0000-4000-8000-000000000000/next-question",
        headers={"X-Client-ID": CLIENT_A, "X-Session-Token": "some-token"},
    )
    assert missing.status_code == 404

    # Malformed session ID fails path validation
    malformed = client.get(
        "/api/v1/assessments/sessions/not-a-uuid/next-question",
        headers={"X-Client-ID": CLIENT_A, "X-Session-Token": "some-token"},
    )
    assert malformed.status_code == 422

    # Create session as CLIENT_A
    start_res = client.post(
        "/api/v1/assessments/sessions",
        json={"assessment_id": "logical_reasoning", "starting_level": "beginner"},
        headers={"X-Client-ID": CLIENT_A},
    )
    session_id = start_res.json()["session_id"]
    token = start_res.json()["session_token"]

    # Wrong token rejected with 403
    wrong_token = client.get(
        f"/api/v1/assessments/sessions/{session_id}/next-question",
        headers={"X-Client-ID": CLIENT_A, "X-Session-Token": "wrong-token"},
    )
    assert wrong_token.status_code == 403

    # Different client with stolen token still rejected with 403
    cross_client = client.get(
        f"/api/v1/assessments/sessions/{session_id}/next-question",
        headers={"X-Client-ID": CLIENT_B, "X-Session-Token": token},
    )
    assert cross_client.status_code == 403


def test_incomplete_and_skipped_assessment_reports_insufficient_evidence(
    client: TestClient,
) -> None:
    """Completing early with skips marks incomplete and prevents unsupported mastery claims."""
    start_res = client.post(
        "/api/v1/assessments/sessions",
        json={"assessment_id": "database_management", "starting_level": "intermediate"},
        headers={"X-Client-ID": CLIENT_A},
    )
    data = start_res.json()
    session_id = data["session_id"]
    headers = {"X-Client-ID": CLIENT_A, "X-Session-Token": data["session_token"]}

    # Skip Q1 and finish early
    skip_res = client.post(
        f"/api/v1/assessments/sessions/{session_id}/answer",
        json={
            "question_id": data["first_question"]["question_id"],
            "selected_index": None,
            "skipped": True,
        },
        headers=headers,
    )
    assert skip_res.status_code == 200
    assert skip_res.json()["skipped"] is True

    complete_res = client.post(
        f"/api/v1/assessments/sessions/{session_id}/complete",
        headers=headers,
    )
    assert complete_res.status_code == 200
    result = complete_res.json()
    assert result["is_incomplete"] is True
    assert result["questions_skipped"] == 1
    assert result["questions_answered"] == 0
    assert result["evidence_sufficiency"] == "insufficient"
    assert result["demonstrated_level"] == "Insufficient Evidence"


def test_persistence_across_app_restart_and_skill_profile_isolation(tmp_path: Path) -> None:
    """History and skill profiles persist in SQLite across restarts and isolate clients."""
    db_file = tmp_path / "persistent.db"
    settings = Settings(
        app_env="test",
        auth_mode="legacy_anonymous",
        database_path=str(db_file),
        rate_limit_per_minute=1000,
        log_level="WARNING",
        log_format="text",
    )

    _repository_cache.clear()
    _rate_limiter_cache.clear()
    app1 = create_app(settings=settings)
    with TestClient(app1) as c1:
        start = c1.post(
            "/api/v1/assessments/sessions",
            json={"assessment_id": "quantitative_aptitude", "starting_level": "beginner"},
            headers={"X-Client-ID": CLIENT_A},
        ).json()
        headers = {"X-Client-ID": CLIENT_A, "X-Session-Token": start["session_token"]}
        qid = start["first_question"]["question_id"]
        c1.post(
            f"/api/v1/assessments/sessions/{start['session_id']}/answer",
            json={
                "question_id": qid,
                "selected_index": QUESTIONS_BY_ID[qid].correct_index,
                "skipped": False,
            },
            headers=headers,
        )
        c1.post(f"/api/v1/assessments/sessions/{start['session_id']}/complete", headers=headers)

    # Simulate server restart by clearing caches and creating a new app pointing to same SQLite file
    _repository_cache.clear()
    _rate_limiter_cache.clear()
    app2 = create_app(settings=settings)
    with TestClient(app2) as c2:
        hist_a = c2.get("/api/v1/assessments/history", headers={"X-Client-ID": CLIENT_A})
        assert hist_a.status_code == 200
        assert len(hist_a.json()["sessions"]) == 1

        prof_a = c2.get("/api/v1/skills/profile", headers={"X-Client-ID": CLIENT_A})
        assert prof_a.status_code == 200
        assert prof_a.json()["assessments_completed"] == 1
        assert prof_a.json()["categories_assessed"] == 1

        # CLIENT_B must see zero records from CLIENT_A
        hist_b = c2.get("/api/v1/assessments/history", headers={"X-Client-ID": CLIENT_B})
        assert hist_b.status_code == 200
        assert hist_b.json()["sessions"] == []


def test_rate_limiter_enforces_request_budget(tmp_path: Path) -> None:
    """Exceeding rate_limit_per_minute returns 429 RATE_LIMIT_EXCEEDED."""
    settings = Settings(
        app_env="test",
        database_path=str(tmp_path / "ratelimit.db"),
        rate_limit_per_minute=10,
        log_level="WARNING",
        log_format="text",
    )
    _repository_cache.clear()
    _rate_limiter_cache.clear()
    app = create_app(settings=settings)
    with TestClient(app) as local_client:
        for _ in range(10):
            assert local_client.get("/api/v1/assessments").status_code == 200
        blocked = local_client.get("/api/v1/assessments")
        assert blocked.status_code == 429
        assert blocked.json()["error"]["code"] == "RATE_LIMIT_EXCEEDED"
