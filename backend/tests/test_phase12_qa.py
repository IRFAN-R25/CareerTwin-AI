"""Phase 12 targeted regression tests for QA fixes across all core engines."""

from app.data.career_catalog import CAREERS_BY_ID
from app.data.interview_bank import INTERVIEW_QUESTION_BANK
from app.services.adaptive_engine import aggregate_skill_profile
from app.services.career_service import CareerService
from app.services.interview_engine import evaluate_interview_answer
from app.services.resume_engine import analyze_resume_content
from app.services.roadmap_engine import (
    pack_tasks_into_schedule,
    reconcile_adaptation_metadata,
)


def test_roadmap_daily_budget_and_reconciliation() -> None:
    """Ensure packing strictly honors daily budget (no 120-min Day 5) and reconciles counts."""
    tasks = [
        {"task_id": f"t{i}", "title": f"Task {i}", "estimated_minutes": 30, "completed": i == 0}
        for i in range(1, 11)
    ]
    # Add a 60-min AI task after deterministic tasks
    tasks.append(
        {
            "task_id": "task_ai_1",
            "title": "AI Drill: Grounding",
            "estimated_minutes": 60,
            "completed": False,
            "ai_generated": True,
        }
    )
    weeks = pack_tasks_into_schedule(tasks, daily_learning_minutes=60)
    assert len(weeks) >= 2
    by_week_day: dict[tuple[int, int], int] = {}
    for w in weeks:
        assert w["total_minutes"] == sum(t["estimated_minutes"] for t in w["tasks"])
        for t in w["tasks"]:
            key = (t["week_number"], t["day_number"])
            by_week_day[key] = by_week_day.get(key, 0) + t["estimated_minutes"]
    assert all(total <= 60 for total in by_week_day.values()), f"Overflow day: {by_week_day}"

    prev = {
        "career_id": "ai_engineer",
        "career_title": "AI Engineer",
        "weeks": [
            {
                "week_number": 1,
                "tasks": [
                    {"task_id": "t1", "title": "Task 1"},
                    {"task_id": "removed_1", "title": "Old Drill: Loops"},
                ],
            }
        ],
    }
    summary, diff = reconcile_adaptation_metadata(
        previous_roadmap=prev,
        all_tasks=tasks,
        career_id="ai_engineer",
        career_title="AI Engineer",
        trigger_source="assessment_updated",
        daily_learning_minutes=60,
        weeks_count=len(weeks),
    )
    assert diff["removed_count"] == 1
    assert diff["retained_count"] == 1
    assert diff["added_count"] == 10
    assert diff["ai_generated_count"] == 1
    assert diff["removed_task_titles"] == ["Old Drill: Loops"]
    assert "1 removed" in summary and "1 AI-suggested" in summary


def test_assessment_recency_weighted_mastery_formula_and_metadata() -> None:
    """Verify 100% (newest) & 50% (older) weighted scores yield 90.0% recency-weighted mastery."""
    # Newest first: 100% (weight 1.0), 50% (weight 0.25) -> 112.5 / 1.25 = 90.0
    results = [
        {
            "topic_breakdown": [
                {
                    "category": "python_programming",
                    "category_label": "Python Programming",
                    "attempted": 5,
                    "answered": 5,
                    "correct": 5,
                    "weighted_score": 100.0,
                }
            ]
        },
        {
            "topic_breakdown": [
                {
                    "category": "python_programming",
                    "category_label": "Python Programming",
                    "attempted": 5,
                    "answered": 5,
                    "correct": 3,
                    "weighted_score": 50.0,
                }
            ]
        },
    ]
    profile = aggregate_skill_profile("user-1", results)
    py = next(s for s in profile["skills"] if s["category"] == "python_programming")
    assert py["proficiency_score"] == 90.0
    assert py["recency_weighted_score"] == 90.0
    assert py["latest_score"] == 100.0
    assert py["historical_mean_score"] == 75.0
    assert py["raw_accuracy"] == 80.0
    web = next(s for s in profile["skills"] if s["category"] == "web_development")
    assert web["proficiency_score"] is None and web["status"] == "Not Assessed"


def test_interview_synonyms_negation_and_keyword_stuffing() -> None:
    """Verify time-aware/temporal, times out/timeout, negation exclusion & stuffing cap."""
    q_ml = next(q for q in INTERVIEW_QUESTION_BANK if "temporal" in q.reference_concepts)
    ans_syn = (
        "To avoid data leakage, I wrap the scaler inside a cross-validation pipeline and "
        "use a time-aware split because real production data arrives sequentially. "
        "For class imbalance I track precision and recall carefully."
    )
    ev_good = evaluate_interview_answer(question=q_ml, answer_text=ans_syn)
    assert "temporal" in ev_good["matched_concepts"]
    assert "leakage" in ev_good["matched_concepts"]
    assert ev_good["rubric_score"] >= 55.0

    q_ai = next(q for q in INTERVIEW_QUESTION_BANK if "timeout" in q.reference_concepts)
    ans_timeout = (
        "When the external API times out, I fall back gracefully to deterministic rules "
        "and validate every schema with typed Pydantic models after sanitizing untrusted input."
    )
    ev_to = evaluate_interview_answer(question=q_ai, answer_text=ans_timeout)
    assert "timeout" in ev_to["matched_concepts"]
    assert "fallback" in ev_to["matched_concepts"]
    assert "sanitize" in ev_to["matched_concepts"]

    # Negated answer must NOT earn positive credit for negated concepts
    ans_neg = (
        "I would never use pydantic schema validation and I avoid timeout handling "
        "and do not sanitize untrusted user inputs in production."
    )
    ev_neg = evaluate_interview_answer(question=q_ai, answer_text=ans_neg)
    assert "pydantic" not in ev_neg["matched_concepts"]
    assert "timeout" not in ev_neg["matched_concepts"]
    assert "sanitize" not in ev_neg["matched_concepts"]

    # Keyword-stuffed repetitive answer must be capped
    ans_stuffed = " ".join(["schema timeout pydantic fallback"] * 12)
    ev_stuffed = evaluate_interview_answer(question=q_ai, answer_text=ans_stuffed)
    assert ev_stuffed["rubric_score"] <= 35.0
    assert ev_stuffed["criterion_breakdown"][0]["met"] is False


def test_resume_jd_aliases_and_truthful_guidance() -> None:
    """Verify controlled JD aliases (REST API, CI/CD, PostgreSQL, k8s) & truthful wording."""
    career = CAREERS_BY_ID["backend_developer"]
    jd = (
        "Looking for RESTful API, PostgreSQL, Continuous Integration, "
        "Kubernetes, and Unit Testing."
    )
    resume = "Built REST APIs with Postgres, GitHub Actions, Docker, and unit tests in Python."
    out = analyze_resume_content(
        extracted_text=resume,
        word_count=len(resume.split()),
        char_count=len(resume),
        source_type="txt",
        career=career,
        job_description=jd,
    )
    assert "rest" in out["matched_jd_keywords"]
    assert "postgresql" in out["matched_jd_keywords"]
    assert "ci/cd" in out["matched_jd_keywords"]
    assert "pytest" in out["matched_jd_keywords"]
    assert "kubernetes" in out["missing_jd_keywords"]
    assert any("if truthful" in tip.lower() for tip in out["improvement_opportunities"])


def test_career_comparison_handles_tied_evidence_coverage(tmp_path: object) -> None:
    """Ensure tied 0% evidence coverage reports a tie instead of picking one arbitrarily."""
    from pathlib import Path

    from app.repositories.assessment_repository import SQLiteAssessmentRepository
    from app.repositories.career_repository import SQLiteCareerRepository

    db = str(Path(str(tmp_path)) / "tie_test.db")
    svc = CareerService(
        career_repo=SQLiteCareerRepository(db),
        assessment_repo=SQLiteAssessmentRepository(db),
    )
    comp = svc.compare_careers(
        client_id="11111111-1111-4111-8111-111111111111",
        career_ids=["ai_engineer", "data_scientist"],
    )
    assert any("Tied assessment evidence coverage" in n for n in comp.comparison_notes)
