"""Pydantic schemas for Phase 9 Account-Scoped Student Analytics."""

from pydantic import BaseModel


class SkillMasteryPoint(BaseModel):
    """Verified domain mastery summary for one skill category."""

    category: str
    category_label: str
    proficiency_score: float | None = None
    demonstrated_level: str | None = None
    questions_answered: int = 0
    is_assessed: bool = False


class AssessmentTrendPoint(BaseModel):
    """Single chronological assessment completion data point."""

    session_id: str
    assessment_title: str
    category_label: str
    overall_score: float
    raw_accuracy: float
    questions_answered: int
    completed_at: str
    date_label: str


class ReassessmentImprovementItem(BaseModel):
    """Observed delta between earliest and latest assessment in the same category."""

    category: str
    category_label: str
    attempts_count: int
    first_score: float
    latest_score: float
    score_delta: float


class CareerAlignmentPoint(BaseModel):
    """Top career alignment comparison point from saved/computed recommendations."""

    career_id: str
    title: str
    alignment_score: float
    evidence_coverage: float


class InterviewTrendPoint(BaseModel):
    """Single chronological mock interview rubric coverage observation."""

    session_id: str
    career_title: str
    mode: str
    rubric_score: float
    created_at: str
    date_label: str


class ResumeTrendPoint(BaseModel):
    """Single chronological sanitized resume keyword analysis observation."""

    analysis_id: str
    career_title: str
    keyword_coverage: float
    jd_overlap: float | None = None
    created_at: str
    date_label: str


class RoadmapVersionPoint(BaseModel):
    """Roadmap version adaptation timeline entry."""

    version_number: int
    career_title: str
    trigger_source: str
    change_summary: str
    created_at: str
    date_label: str


class PreparationMilestoneItem(BaseModel):
    """Verifiable career preparation milestone status."""

    key: str
    label: str
    completed: bool
    detail: str


class StudentAnalyticsOverviewResponse(BaseModel):
    """Account-scoped Phase 9 student analytics aggregated strictly from persisted records."""

    user_id: str
    target_career_id: str | None = None
    target_career_title: str | None = None
    assessments_completed: int
    overall_mastery_score: float | None = None
    daily_learning_minutes: int
    roadmap_completion_percentage: float
    roadmap_completed_tasks: int
    roadmap_total_tasks: int
    estimated_completed_minutes: int
    estimated_remaining_minutes: int
    self_reported_skills: list[str]
    demonstrated_skills: list[str]
    unassessed_categories: list[str]
    skill_gap_distribution: dict[str, int]
    skill_mastery_series: list[SkillMasteryPoint]
    career_alignment_comparison: list[CareerAlignmentPoint]
    assessment_history_series: list[AssessmentTrendPoint]
    reassessment_improvements: list[ReassessmentImprovementItem]
    roadmap_version_trends: list[RoadmapVersionPoint]
    interview_performance_series: list[InterviewTrendPoint]
    resume_history_series: list[ResumeTrendPoint]
    milestones: list[PreparationMilestoneItem]
    disclaimer: str
