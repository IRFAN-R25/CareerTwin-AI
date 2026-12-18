"""Pydantic schemas for Phase 3 student profiles, careers, and recommendations."""

from typing import Literal

from pydantic import BaseModel, Field, field_validator

from app.data.question_models import DifficultyLevel
from app.services.ai_provider import AIModeKind, CareerInsightsAIOutput


class StudentCareerProfileRequest(BaseModel):
    """Validated student onboarding and career profile payload."""

    department: str = Field(..., min_length=2, max_length=120)
    academic_year: str = Field(..., min_length=2, max_length=80)
    self_reported_skills: list[str] = Field(default_factory=list, max_length=30)
    career_interests: list[str] = Field(..., min_length=1, max_length=20)
    preferred_roles: list[str] = Field(default_factory=list, max_length=15)
    experience_level: DifficultyLevel = "beginner"
    daily_learning_minutes: int = Field(default=60, ge=15, le=480)
    short_term_goal: str = Field(..., min_length=5, max_length=400)
    long_term_goal: str = Field(default="", max_length=400)

    @field_validator("department", "academic_year", "short_term_goal", "long_term_goal")
    @classmethod
    def strip_text(cls, value: str) -> str:
        """Trim surrounding whitespace."""
        return value.strip()

    @field_validator("self_reported_skills", "career_interests", "preferred_roles")
    @classmethod
    def normalize_string_lists(cls, items: list[str]) -> list[str]:
        """Deduplicate and strip list entries while rejecting blank strings."""
        cleaned: list[str] = []
        seen: set[str] = set()
        for item in items:
            trimmed = item.strip()
            if not trimmed:
                continue
            key = trimmed.lower()
            if key not in seen:
                seen.add(key)
                cleaned.append(trimmed[:80])
        return cleaned


class StudentCareerProfileResponse(BaseModel):
    """Persisted student career profile clearly separating self-reported vs verified skills."""

    client_id: str
    configured: bool
    department: str
    academic_year: str
    self_reported_skills: list[str]
    assessment_verified_skills: list[str]
    career_interests: list[str]
    preferred_roles: list[str]
    experience_level: DifficultyLevel
    daily_learning_minutes: int
    short_term_goal: str
    long_term_goal: str
    updated_at: str | None = None


class CareerSkillWeightView(BaseModel):
    """Public view of one weighted career skill requirement."""

    skill: str
    weight: float
    assessment_category: str | None = None


class CareerSummaryView(BaseModel):
    """Catalog summary for exploring any of the 15 supported careers."""

    id: str
    title: str
    domain: str
    description: str
    required_technical_skills: list[CareerSkillWeightView]
    relevant_soft_skills: list[str]
    foundational_prerequisites: list[str]
    learning_objectives: list[str]
    is_saved: bool = False


class CareerCatalogResponse(BaseModel):
    """Response for GET /api/v1/careers."""

    careers: list[CareerSummaryView]
    total_count: int


class ScoreBreakdownView(BaseModel):
    """Transparent component scores and weights explaining career alignment."""

    assessment_alignment: float
    interest_alignment: float
    preference_alignment: float
    experience_alignment: float
    prerequisite_alignment: float
    weights_used: dict[str, float]


class CareerRecommendationItem(BaseModel):
    """Single ranked career recommendation with evidence coverage and reasoning."""

    rank: int
    career_id: str
    title: str
    domain: str
    description: str
    alignment_score: float
    evidence_coverage: float
    evidence_status: Literal["insufficient", "partial", "strong"]
    readiness_note: str
    score_breakdown: ScoreBreakdownView
    verified_matched_skills: list[str]
    self_reported_matched_skills: list[str]
    unassessed_skills: list[str]
    missing_skills: list[str]
    recommended_next_assessments: list[str]
    explanation_reasons: list[str]
    ai_personalized_explanation: str | None = None
    ai_insights: CareerInsightsAIOutput | None = None
    is_saved: bool = False


class RecommendationListResponse(BaseModel):
    """Response for GET /api/v1/recommendations and POST /api/v1/recommendations/refresh."""

    client_id: str
    snapshot_id: str | None = None
    generated_at: str
    trigger_source: str
    profile_configured: bool
    assessments_completed: int
    explanation_engine: Literal["rule_based_deterministic", "hybrid_llm_enhanced"]
    ai_provider_active: bool
    ai_provider_label: str
    ai_mode: AIModeKind = "rule_based"
    ai_mode_label: str = "Rule-based analysis"
    ai_fallback_used: bool = False
    ai_limitations: str | None = None
    recommendations: list[CareerRecommendationItem]
    disclaimer: str


class CareerDetailResponse(BaseModel):
    """Full career blueprint plus personalized alignment for GET /api/v1/careers/{career_id}."""

    id: str
    title: str
    domain: str
    description: str
    required_technical_skills: list[CareerSkillWeightView]
    relevant_soft_skills: list[str]
    foundational_prerequisites: list[str]
    typical_responsibilities: list[str]
    beginner_projects: list[str]
    learning_objectives: list[str]
    is_saved: bool = False
    personalized_alignment: CareerRecommendationItem | None = None


class CareerCompareRequest(BaseModel):
    """Request body for POST /api/v1/careers/compare."""

    career_ids: list[str] = Field(..., min_length=2, max_length=3)


class CareerComparisonEntry(BaseModel):
    """Compared career entry with alignment and curriculum details."""

    career: CareerDetailResponse


class CareerCompareResponse(BaseModel):
    """Response for POST /api/v1/careers/compare."""

    compared_careers: list[CareerDetailResponse]
    comparison_notes: list[str]


class SaveCareerRequest(BaseModel):
    """Request body for saving a preferred career."""

    career_id: str = Field(..., min_length=2, max_length=64, pattern=r"^[a-z0-9_]+$")
    notes: str = Field(default="", max_length=300)


class SavedCareerEntry(BaseModel):
    """Saved career preference record."""

    career_id: str
    title: str
    domain: str
    notes: str
    saved_at: str


class SavedCareersResponse(BaseModel):
    """Response for GET /api/v1/careers/saved/list."""

    client_id: str
    saved_careers: list[SavedCareerEntry]


class RecommendationHistoryEntry(BaseModel):
    """Snapshot summary in recommendation history."""

    snapshot_id: str
    trigger_source: str
    top_career_id: str
    top_career_title: str
    top_score: float
    explanation_engine: str
    created_at: str


class RecommendationHistoryResponse(BaseModel):
    """Response for GET /api/v1/recommendations/history."""

    client_id: str
    history: list[RecommendationHistoryEntry]
