"""Phase 9 automated tests for account-scoped Student Analytics overview endpoint."""

from pathlib import Path

from app.core.config import Settings
from app.main import create_app
from fastapi.testclient import TestClient

CLIENT_1 = "1111aaaa-1111-4111-8111-11111111aaaa"
CLIENT_2 = "2222bbbb-2222-4222-8222-22222222bbbb"


def test_analytics_overview_genuine_data_and_isolation(tmp_path: Path) -> None:
    """Verify analytics never fabricates history, computes deltas, and isolates users."""
    db_path = tmp_path / "phase9_analytics.db"
    settings = Settings(
        app_name="CareerTwin Analytics Test",
        app_version="0.9.0",
        app_env="test",
        auth_mode="legacy_anonymous",
        database_path=str(db_path),
        rate_limit_per_minute=1000,
        ai_provider="mock",
        log_level="WARNING",
        log_format="text",
    )
    app = create_app(settings=settings)
    h1 = {"X-Client-ID": CLIENT_1}
    h2 = {"X-Client-ID": CLIENT_2}

    with TestClient(app) as client:
        # Fresh user starts with empty histories and zero fabricated metrics
        empty_res = client.get("/api/v1/analytics/overview", headers=h1)
        assert empty_res.status_code == 200
        empty_body = empty_res.json()
        assert empty_body["assessments_completed"] == 0
        assert empty_body["overall_mastery_score"] is None
        assert empty_body["assessment_history_series"] == []
        assert empty_body["interview_performance_series"] == []
        assert empty_body["resume_history_series"] == []
        assert empty_body["reassessment_improvements"] == []

        # User 1 completes profile + 2 Python assessments + roadmap + task + interview + resume
        assert (
            client.put(
                "/api/v1/profile",
                headers=h1,
                json={
                    "department": "Computer Science",
                    "academic_year": "3rd Year",
                    "self_reported_skills": ["FastAPI"],
                    "career_interests": ["Backend Engineering"],
                    "preferred_roles": ["Backend Developer"],
                    "experience_level": "intermediate",
                    "daily_learning_minutes": 45,
                    "short_term_goal": "Track verified mastery deltas accurately.",
                    "long_term_goal": "Build scalable services.",
                },
            ).status_code
            == 200
        )

        for ans_idx in (0, 1):
            start = client.post(
                "/api/v1/assessments/sessions",
                headers=h1,
                json={"assessment_id": "python_programming", "starting_level": "beginner"},
            ).json()
            q = start["first_question"]
            token_hdr = {**h1, "X-Session-Token": start["session_token"]}
            while q is not None:
                step = client.post(
                    f"/api/v1/assessments/sessions/{start['session_id']}/answer",
                    headers=token_hdr,
                    json={
                        "question_id": q["question_id"],
                        "selected_index": ans_idx,
                        "skipped": False,
                    },
                ).json()
                q = step["next_question"]
            assert (
                client.post(
                    f"/api/v1/assessments/sessions/{start['session_id']}/complete",
                    headers=token_hdr,
                ).status_code
                == 200
            )

        client.post(
            "/api/v1/roadmaps/generate", headers=h1, json={"career_id": "backend_developer"}
        )

        res1 = client.get("/api/v1/analytics/overview", headers=h1)
        assert res1.status_code == 200
        b1 = res1.json()
        assert b1["assessments_completed"] == 2
        assert len(b1["assessment_history_series"]) == 2
        assert len(b1["reassessment_improvements"]) == 1
        assert b1["reassessment_improvements"][0]["attempts_count"] == 2
        assert b1["daily_learning_minutes"] == 45
        assert b1["roadmap_total_tasks"] > 0

        # User 2 sees completely isolated clean metrics
        res2 = client.get("/api/v1/analytics/overview", headers=h2)
        assert res2.status_code == 200
        b2 = res2.json()
        assert b2["assessments_completed"] == 0
        assert b2["assessment_history_series"] == []
        assert b2["roadmap_total_tasks"] == 0
