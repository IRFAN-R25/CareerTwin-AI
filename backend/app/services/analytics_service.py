"""Business service computing genuine account-scoped Student Analytics without fabricated data."""

from contextlib import nullcontext
from typing import Any

from app.data.career_catalog import CAREERS_BY_ID
from app.repositories.ai_repository import AIRepositoryPort
from app.repositories.assessment_repository import AssessmentRepositoryPort
from app.repositories.career_repository import CareerRepositoryPort
from app.repositories.interview_repository import InterviewRepositoryPort
from app.repositories.postgres_repositories import postgres_user_tx_scope
from app.repositories.resume_repository import ResumeRepositoryPort
from app.repositories.roadmap_repository import RoadmapRepositoryPort
from app.repositories.skill_gap_repository import SkillGapRepositoryPort
from app.schemas.analytics import (
    AssessmentTrendPoint,
    CareerAlignmentPoint,
    InterviewTrendPoint,
    PreparationMilestoneItem,
    ReassessmentImprovementItem,
    ResumeTrendPoint,
    RoadmapVersionPoint,
    SkillMasteryPoint,
    StudentAnalyticsOverviewResponse,
)
from app.services.adaptive_engine import aggregate_skill_profile

ANALYTICS_DISCLAIMER = (
    "Analytics reflect only your verified assessments, persisted roadmaps, mock interview "
    "rubrics, and sanitized resume keyword history. Unassessed areas represent missing "
    "evidence rather than deficits."
)


def _short_date(iso_ts: str) -> str:
    return iso_ts[:10] if len(iso_ts) >= 10 else iso_ts


class AnalyticsService:
    """Aggregates persisted historical trends strictly for a single student account."""

    def __init__(
        self,
        *,
        assessment_repo: AssessmentRepositoryPort,
        career_repo: CareerRepositoryPort,
        skill_gap_repo: SkillGapRepositoryPort,
        roadmap_repo: RoadmapRepositoryPort,
        interview_repo: InterviewRepositoryPort,
        resume_repo: ResumeRepositoryPort,
        ai_repo: AIRepositoryPort,
    ) -> None:
        self._assessment_repo = assessment_repo
        self._career_repo = career_repo
        self._skill_gap_repo = skill_gap_repo
        self._roadmap_repo = roadmap_repo
        self._interview_repo = interview_repo
        self._resume_repo = resume_repo
        self._ai_repo = ai_repo

    def get_overview(self, *, user_id: str) -> StudentAnalyticsOverviewResponse:
        """Compute account-scoped analytics exclusively from persisted student artifacts."""
        pg_url = str(getattr(self._career_repo, "database_url", "") or "")
        tx_scope = postgres_user_tx_scope(pg_url, user_id) if pg_url else nullcontext()
        with tx_scope:
            return self._compute_overview(user_id=user_id)

    def _compute_overview(self, *, user_id: str) -> StudentAnalyticsOverviewResponse:
        profile_rec = self._career_repo.get_career_profile(user_id)
        profile_data = profile_rec.profile if profile_rec else {}
        saved_careers = self._career_repo.list_saved_careers(user_id)
        latest_rec = self._career_repo.get_latest_snapshot(user_id)

        results = self._assessment_repo.list_client_results(user_id)
        skill_profile = self._assessment_repo.get_skill_profile(user_id)
        if skill_profile is None:
            skill_profile = aggregate_skill_profile(
                client_id=user_id,
                completed_results=[r.summary for r in results],
            )

        mastery_series: list[SkillMasteryPoint] = []
        demonstrated_skills: list[str] = []
        unassessed_categories: list[str] = []
        for entry in skill_profile.get("skills", []):
            if not isinstance(entry, dict):
                continue
            score = entry.get("proficiency_score")
            answered = int(entry.get("questions_answered", 0))
            label = str(entry.get("category_label", ""))
            cat = str(entry.get("category", ""))
            is_assessed = score is not None and answered > 0
            if is_assessed:
                demonstrated_skills.append(label)
            else:
                unassessed_categories.append(label)
            mastery_series.append(
                SkillMasteryPoint(
                    category=cat,
                    category_label=label,
                    proficiency_score=float(score) if score is not None else None,
                    demonstrated_level=(
                        str(entry.get("demonstrated_level"))
                        if entry.get("demonstrated_level")
                        else None
                    ),
                    questions_answered=answered,
                    is_assessed=is_assessed,
                )
            )

        # Chronological assessment history (oldest first for trend chart)
        assessment_series: list[AssessmentTrendPoint] = []
        by_category: dict[str, list[tuple[str, float]]] = {}
        for res in reversed(results):
            s: dict[str, Any] = res.summary
            breakdown = s.get("topic_breakdown", [])
            primary_cat = (
                str(breakdown[0].get("category", ""))
                if breakdown
                else str(s.get("assessment_id", ""))
            )
            primary_lbl = (
                str(breakdown[0].get("category_label", ""))
                if breakdown
                else str(s.get("assessment_title", ""))
            )
            score_val = float(s.get("overall_score", 0.0))
            by_category.setdefault(primary_cat, []).append((primary_lbl, score_val))
            assessment_series.append(
                AssessmentTrendPoint(
                    session_id=res.session_id,
                    assessment_title=str(s.get("assessment_title", "Skill Assessment")),
                    category_label=primary_lbl,
                    overall_score=score_val,
                    raw_accuracy=float(s.get("raw_accuracy", 0.0)),
                    questions_answered=int(s.get("questions_answered", 0)),
                    completed_at=res.created_at,
                    date_label=_short_date(res.created_at),
                )
            )

        reassessment_deltas: list[ReassessmentImprovementItem] = []
        for cat_id, scores in by_category.items():
            if len(scores) >= 2:
                lbl = scores[0][0]
                first_s = scores[0][1]
                last_s = scores[-1][1]
                reassessment_deltas.append(
                    ReassessmentImprovementItem(
                        category=cat_id,
                        category_label=lbl,
                        attempts_count=len(scores),
                        first_score=first_s,
                        latest_score=last_s,
                        score_delta=round(last_s - first_s, 1),
                    )
                )

        # Career alignment top 6
        career_comparison: list[CareerAlignmentPoint] = []
        if latest_rec:
            for rec_item in latest_rec.payload.get("recommendations", [])[:6]:
                career_comparison.append(
                    CareerAlignmentPoint(
                        career_id=str(rec_item.get("career_id", "")),
                        title=str(rec_item.get("title", "")),
                        alignment_score=float(rec_item.get("alignment_score", 0.0)),
                        evidence_coverage=float(rec_item.get("evidence_coverage", 0.0)),
                    )
                )

        active_roadmap = self._roadmap_repo.get_active_roadmap(user_id)
        roadmap_history = self._roadmap_repo.list_history(user_id, limit=15)

        target_career_id: str | None = None
        target_career_title: str | None = None
        if active_roadmap:
            target_career_id = active_roadmap.career_id
            target_career_title = str(active_roadmap.payload.get("career_title", ""))
        elif saved_careers:
            target_career_id = saved_careers[0].career_id
            target_career_title = (
                CAREERS_BY_ID[target_career_id].title
                if target_career_id in CAREERS_BY_ID
                else target_career_id
            )
        elif latest_rec:
            target_career_id = latest_rec.top_career_id
            target_career_title = latest_rec.top_career_title

        gap_snap = (
            self._skill_gap_repo.get_latest_snapshot(user_id, target_career_id)
            if target_career_id
            else self._skill_gap_repo.get_latest_any_career_snapshot(user_id)
        )
        gap_dist: dict[str, int] = (
            dict(gap_snap.payload.get("counts_by_classification", {})) if gap_snap else {}
        )

        total_tasks = int(active_roadmap.payload.get("total_tasks", 0)) if active_roadmap else 0
        completed_tasks = (
            int(active_roadmap.payload.get("completed_tasks", 0)) if active_roadmap else 0
        )
        completion_pct = (
            float(active_roadmap.payload.get("completion_percentage", 0.0))
            if active_roadmap
            else 0.0
        )
        est_total = (
            int(active_roadmap.payload.get("estimated_total_minutes", 0)) if active_roadmap else 0
        )
        est_rem = (
            int(active_roadmap.payload.get("estimated_remaining_minutes", 0))
            if active_roadmap
            else 0
        )
        est_done = max(0, est_total - est_rem)

        roadmap_versions = [
            RoadmapVersionPoint(
                version_number=row.version_number,
                career_title=row.career_title,
                trigger_source=row.trigger_source,
                change_summary=row.change_summary,
                created_at=row.created_at,
                date_label=_short_date(row.created_at),
            )
            for row in reversed(roadmap_history)
        ]

        interview_hist = self._interview_repo.list_history(user_id, limit=15)
        interview_series: list[InterviewTrendPoint] = []
        for iv in reversed(interview_hist):
            score = iv.payload.get("overall_rubric_score")
            if score is not None:
                interview_series.append(
                    InterviewTrendPoint(
                        session_id=iv.session_id,
                        career_title=iv.career_title,
                        mode=iv.mode,
                        rubric_score=float(score),
                        created_at=iv.created_at,
                        date_label=_short_date(iv.created_at),
                    )
                )

        resume_hist = self._resume_repo.list_history(user_id, limit=15)
        resume_series = [
            ResumeTrendPoint(
                analysis_id=r.analysis_id,
                career_title=r.career_title,
                keyword_coverage=float(r.payload.get("keyword_coverage_percentage", 0.0)),
                jd_overlap=(
                    float(r.payload["jd_keyword_overlap_percentage"])
                    if r.payload.get("jd_keyword_overlap_percentage") is not None
                    else None
                ),
                created_at=r.created_at,
                date_label=_short_date(r.created_at),
            )
            for r in reversed(resume_hist)
        ]

        convs = self._ai_repo.list_conversations(user_id, limit=5)

        milestones = [
            PreparationMilestoneItem(
                key="profile_configured",
                label="Career Onboarding Completed",
                completed=profile_rec is not None,
                detail="Student department, study budget, and goals captured."
                if profile_rec
                else "Pending onboarding completion.",
            ),
            PreparationMilestoneItem(
                key="first_assessment",
                label="First Skill Assessment Verified",
                completed=len(results) > 0,
                detail=f"{len(results)} diagnostic assessment(s) recorded."
                if results
                else "No assessments completed yet.",
            ),
            PreparationMilestoneItem(
                key="career_saved",
                label="Target Career Bookmarked",
                completed=len(saved_careers) > 0,
                detail=f"{len(saved_careers)} career path(s) saved."
                if saved_careers
                else "Bookmark a preferred career in Explorer.",
            ),
            PreparationMilestoneItem(
                key="roadmap_task",
                label="Adaptive Roadmap Progress",
                completed=completed_tasks > 0,
                detail=f"{completed_tasks}/{total_tasks} roadmap task(s) finished."
                if active_roadmap
                else "Generate a career roadmap to start milestones.",
            ),
            PreparationMilestoneItem(
                key="mock_interview",
                label="Mock Interview Practiced",
                completed=len(interview_series) > 0,
                detail=f"{len(interview_series)} scored practice session(s)."
                if interview_series
                else "No scored interview session yet.",
            ),
            PreparationMilestoneItem(
                key="resume_checked",
                label="Sanitized Resume Checked",
                completed=len(resume_series) > 0,
                detail=f"{len(resume_series)} privacy-safe check(s) completed."
                if resume_series
                else "Upload a resume to inspect keyword alignment.",
            ),
            PreparationMilestoneItem(
                key="mentor_used",
                label="AI Career Mentor Consulted",
                completed=len(convs) > 0,
                detail=f"{len(convs)} active Mentor thread(s)."
                if convs
                else "Ask a question on AI Mentor.",
            ),
        ]

        return StudentAnalyticsOverviewResponse(
            user_id=user_id,
            target_career_id=target_career_id,
            target_career_title=target_career_title,
            assessments_completed=len(results),
            overall_mastery_score=(
                float(skill_profile["overall_mastery_score"])
                if skill_profile.get("overall_mastery_score") is not None
                else None
            ),
            daily_learning_minutes=int(profile_data.get("daily_learning_minutes", 60)),
            roadmap_completion_percentage=completion_pct,
            roadmap_completed_tasks=completed_tasks,
            roadmap_total_tasks=total_tasks,
            estimated_completed_minutes=est_done,
            estimated_remaining_minutes=est_rem,
            self_reported_skills=list(profile_data.get("self_reported_skills", [])),
            demonstrated_skills=demonstrated_skills,
            unassessed_categories=unassessed_categories,
            skill_gap_distribution=gap_dist,
            skill_mastery_series=mastery_series,
            career_alignment_comparison=career_comparison,
            assessment_history_series=assessment_series,
            reassessment_improvements=reassessment_deltas,
            roadmap_version_trends=roadmap_versions,
            interview_performance_series=interview_series,
            resume_history_series=resume_series,
            milestones=milestones,
            disclaimer=ANALYTICS_DISCLAIMER,
        )
