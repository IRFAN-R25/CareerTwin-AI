"""Unified authorized Student Career Intelligence Profile & PII-minimized context builder."""

from contextlib import nullcontext
from typing import Any

from app.data.career_catalog import CAREERS_BY_ID
from app.repositories.assessment_repository import AssessmentRepositoryPort
from app.repositories.career_repository import CareerRepositoryPort
from app.repositories.interview_repository import InterviewRepositoryPort
from app.repositories.postgres_repositories import postgres_user_tx_scope
from app.repositories.resume_repository import ResumeRepositoryPort
from app.repositories.roadmap_repository import RoadmapRepositoryPort
from app.repositories.skill_gap_repository import SkillGapRepositoryPort
from app.services.adaptive_engine import aggregate_skill_profile


def build_student_intelligence_profile(
    *,
    user_id: str,
    assessment_repo: AssessmentRepositoryPort,
    career_repo: CareerRepositoryPort,
    skill_gap_repo: SkillGapRepositoryPort,
    roadmap_repo: RoadmapRepositoryPort,
    interview_repo: InterviewRepositoryPort,
    resume_repo: ResumeRepositoryPort,
) -> dict[str, Any]:
    """Assemble strictly authorized, evidence-separated intelligence profile for one user."""
    evidence_catalog: dict[str, str] = {}
    pg_url = str(getattr(career_repo, "database_url", "") or "")
    tx_scope = postgres_user_tx_scope(pg_url, user_id) if pg_url else nullcontext()

    with tx_scope:
        career_profile_rec = career_repo.get_career_profile(user_id)
        profile_data = career_profile_rec.profile if career_profile_rec else {}
        saved_careers = career_repo.list_saved_careers(user_id)
        latest_rec = career_repo.get_latest_snapshot(user_id)

        skill_profile = assessment_repo.get_skill_profile(user_id)
        assessment_results = assessment_repo.list_client_results(user_id)
    if skill_profile is None:
        skill_profile = aggregate_skill_profile(
            client_id=user_id,
            completed_results=[r.summary for r in assessment_results],
        )

    verified_skills: list[dict[str, Any]] = []
    unassessed_categories: list[str] = []
    for entry in skill_profile.get("skills", []):
        if not isinstance(entry, dict):
            continue
        score = entry.get("proficiency_score")
        answered = int(entry.get("questions_answered", 0))
        label = str(entry.get("category_label", ""))
        cat_id = str(entry.get("category", ""))
        if score is not None and answered > 0:
            ev_id = f"evidence:assess:{cat_id}"
            evidence_catalog[ev_id] = f"{label}: {score}% across {answered} questions"
            verified_skills.append(
                {
                    "category": cat_id,
                    "label": label,
                    "proficiency_score": score,
                    "demonstrated_level": entry.get("demonstrated_level"),
                    "evidence_id": ev_id,
                }
            )
        else:
            unassessed_categories.append(label)

        # Top or active career context
        active_roadmap = roadmap_repo.get_active_roadmap(user_id)
        roadmap_history = roadmap_repo.list_history(user_id, limit=5)
        top_career_id: str | None = None
        top_career_title: str | None = None

        if active_roadmap:
            top_career_id = active_roadmap.career_id
            top_career_title = str(active_roadmap.payload.get("career_title", ""))
            evidence_catalog[f"evidence:roadmap:v{active_roadmap.version_number}"] = (
                f"Roadmap v{active_roadmap.version_number} for {top_career_title}: "
                f"{active_roadmap.payload.get('completed_tasks', 0)}/"
                f"{active_roadmap.payload.get('total_tasks', 0)} tasks completed"
            )
        elif saved_careers:
            top_career_id = saved_careers[0].career_id
            top_career_title = (
                CAREERS_BY_ID[top_career_id].title
                if top_career_id in CAREERS_BY_ID
                else top_career_id
            )
        elif latest_rec:
            top_career_id = latest_rec.top_career_id
            top_career_title = latest_rec.top_career_title

        if latest_rec:
            evidence_catalog[f"evidence:rec:{latest_rec.top_career_id}"] = (
                f"Top recommendation: {latest_rec.top_career_title} "
                f"({latest_rec.top_score}% alignment)"
            )

        gap_snapshot = (
            skill_gap_repo.get_latest_snapshot(user_id, top_career_id)
            if top_career_id
            else skill_gap_repo.get_latest_any_career_snapshot(user_id)
        )
        top_gap_skill: str | None = None
        if gap_snapshot:
            priorities = gap_snapshot.payload.get("learning_priorities", [])
            if priorities:
                top_gap_skill = str(priorities[0].get("skill"))
            evidence_catalog[f"evidence:gap:{gap_snapshot.career_id}"] = (
                f"Skill gap snapshot for {gap_snapshot.career_title}: "
                f"{gap_snapshot.career_preparation_progress}% ready, "
                f"{gap_snapshot.assessment_evidence_coverage}% evidence coverage"
            )

        next_roadmap_task: str | None = None
        if active_roadmap:
            for week in active_roadmap.payload.get("weeks", []):
                for task in week.get("tasks", []):
                    if not task.get("completed"):
                        next_roadmap_task = str(task.get("title"))
                        break
                if next_roadmap_task:
                    break

        interview_hist = interview_repo.list_history(user_id, limit=5)
        resume_hist = resume_repo.list_history(user_id, limit=5)
    latest_interview_score: float | None = None
    interview_missing_concepts: list[str] = []
    if interview_hist:
        latest_iv = interview_hist[0]
        latest_interview_score = latest_iv.payload.get("overall_rubric_score")
        for ev in latest_iv.payload.get("evaluations", []):
            for mc in ev.get("missing_concepts", []):
                if mc not in interview_missing_concepts:
                    interview_missing_concepts.append(str(mc))
        score_label = (
            f"{latest_interview_score}%" if latest_interview_score is not None else "in progress"
        )
        evidence_catalog[f"evidence:interview:{latest_iv.career_id}"] = (
            f"Latest {latest_iv.mode} interview ({latest_iv.career_title}): {score_label} rubric"
        )

    latest_resume_cov: float | None = None
    if resume_hist:
        latest_res = resume_hist[0]
        latest_resume_cov = float(latest_res.payload.get("keyword_coverage_percentage", 0.0))
        evidence_catalog[f"evidence:resume:{latest_res.career_id}"] = (
            f"Resume check for {latest_res.career_title}: {latest_resume_cov}% keyword coverage"
        )

    # Previous vs latest assessment comparison per category (newest-first results)
    attempts_by_cat: dict[str, list[dict[str, Any]]] = {}
    for res in assessment_results:
        for item in res.summary.get("topic_breakdown", []):
            if not isinstance(item, dict):
                continue
            slug = str(item.get("category", ""))
            attempts_by_cat.setdefault(slug, []).append(
                {
                    "category_label": str(item.get("category_label", slug)),
                    "weighted_score": float(item.get("weighted_score", 0.0)),
                    "raw_accuracy": float(item.get("accuracy", 0.0)),
                    "created_at": res.created_at,
                }
            )
    assessment_comparison: list[dict[str, Any]] = []
    for slug, cat_attempts in sorted(attempts_by_cat.items()):
        latest_att = cat_attempts[0]
        prev_att = cat_attempts[1] if len(cat_attempts) >= 2 else None
        assessment_comparison.append(
            {
                "category": slug,
                "category_label": latest_att["category_label"],
                "attempts_count": len(cat_attempts),
                "latest_weighted_score": latest_att["weighted_score"],
                "latest_raw_accuracy": latest_att["raw_accuracy"],
                "previous_weighted_score": (
                    prev_att["weighted_score"] if prev_att is not None else None
                ),
                "previous_raw_accuracy": (
                    prev_att["raw_accuracy"] if prev_att is not None else None
                ),
                "delta_weighted_score": (
                    round(latest_att["weighted_score"] - prev_att["weighted_score"], 1)
                    if prev_att is not None
                    else None
                ),
            }
        )

    removed_roadmap_tasks: list[str] = []
    if active_roadmap and isinstance(active_roadmap.payload.get("_removed_task_titles"), list):
        removed_roadmap_tasks = [
            str(t) for t in active_roadmap.payload["_removed_task_titles"] if str(t).strip()
        ]

    return {
        "user_id": user_id,
        "verified_assessment_evidence": {
            "assessments_completed": len(assessment_results),
            "overall_mastery_score": skill_profile.get("overall_mastery_score"),
            "verified_skills": verified_skills,
            "assessment_comparison": assessment_comparison,
            "skill_gap_summary": {
                "career_id": gap_snapshot.career_id if gap_snapshot else None,
                "preparation_progress": (
                    gap_snapshot.career_preparation_progress if gap_snapshot else None
                ),
                "evidence_coverage": (
                    gap_snapshot.assessment_evidence_coverage if gap_snapshot else None
                ),
                "top_gap_skill": top_gap_skill,
            },
            "roadmap_progress": {
                "career_id": active_roadmap.career_id if active_roadmap else None,
                "version_number": active_roadmap.version_number if active_roadmap else None,
                "completed_tasks": (
                    active_roadmap.payload.get("completed_tasks", 0) if active_roadmap else 0
                ),
                "total_tasks": (
                    active_roadmap.payload.get("total_tasks", 0) if active_roadmap else 0
                ),
                "next_task": next_roadmap_task,
                "latest_change": (
                    roadmap_history[0].change_summary if roadmap_history else None
                ),
                "removed_task_titles": removed_roadmap_tasks,
            },
            "mock_interview_summary": {
                "sessions_count": len(interview_hist),
                "latest_rubric_score": latest_interview_score,
                "missing_concepts_sample": interview_missing_concepts[:5],
            },
            "sanitized_resume_summary": {
                "analyses_count": len(resume_hist),
                "latest_keyword_coverage": latest_resume_cov,
            },
        },
        "self_reported_information": {
            "configured": bool(career_profile_rec),
            "department": profile_data.get("department", ""),
            "academic_year": profile_data.get("academic_year", ""),
            "self_reported_skills": list(profile_data.get("self_reported_skills", [])),
            "career_interests": list(profile_data.get("career_interests", [])),
            "preferred_roles": list(profile_data.get("preferred_roles", [])),
            "daily_learning_minutes": int(profile_data.get("daily_learning_minutes", 60)),
            "short_term_goal": profile_data.get("short_term_goal", ""),
            "long_term_goal": profile_data.get("long_term_goal", ""),
            "saved_careers": [c.career_id for c in saved_careers],
        },
        "unknown_or_unassessed_areas": unassessed_categories,
        "ai_guidance_summary": {
            "top_career_id": top_career_id,
            "top_career_title": top_career_title,
        },
        "evidence_catalog": evidence_catalog,
        "allowed_evidence_ids": list(evidence_catalog.keys()),
    }
