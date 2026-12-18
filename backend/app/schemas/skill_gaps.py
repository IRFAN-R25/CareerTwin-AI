"""Pydantic schemas for Phase 4 Intelligent Skill Gap Analysis."""

from typing import Literal

from pydantic import BaseModel

from app.services.ai_provider import AIModeKind, SkillGapInsightsAIOutput

SkillGapClassification = Literal[
    "demonstrated_strength",
    "developing_skill",
    "verified_skill_gap",
    "self_reported_unverified",
    "unassessed",
]

LearningPriorityLevel = Literal["high", "medium", "low"]


class SkillRequirementDetail(BaseModel):
    """Detailed career skill requirement specification."""

    skill: str
    weight: float
    tier: Literal["foundational", "core", "advanced"]
    required_proficiency: float
    assessment_category: str | None = None
    assessment_category_label: str | None = None
    is_framework_specific: bool
    prerequisites: list[str]
    why_it_matters: str


class SkillGapItem(BaseModel):
    """Per-skill gap diagnosis, evidence classification, and personalized action."""

    skill: str
    weight: float
    tier: Literal["foundational", "core", "advanced"]
    classification: SkillGapClassification
    classification_label: str
    priority: LearningPriorityLevel
    priority_score: float
    current_proficiency: float | None = None
    target_proficiency: float
    gap_points: float | None = None
    domain_context_score: float | None = None
    is_framework_specific: bool
    assessment_category: str | None = None
    assessment_category_label: str | None = None
    questions_answered: int = 0
    uncertainty_flag: bool = False
    prerequisite_blocked: bool = False
    prerequisites: list[str]
    why_it_matters: str
    evidence_note: str
    recommended_action: str
    practical_exercise: str
    relevant_reassessment: str | None = None


class MissingPrerequisiteItem(BaseModel):
    """Missing or unverified prerequisite blocking downstream mastery."""

    prerequisite: str
    status: Literal["verified_gap", "unverified", "partially_met"]
    impacted_skills: list[str]
    reason: str


class LearningPriorityItem(BaseModel):
    """Ordered actionable learning priority prepared for Phase 5 roadmap generation."""

    rank: int
    skill: str
    priority: LearningPriorityLevel
    priority_score: float
    classification: SkillGapClassification
    target_proficiency: float
    current_proficiency: float | None = None
    recommended_action: str
    practical_exercise: str
    relevant_reassessment: str | None = None
    rationale: str


class RoadmapHandoffPayload(BaseModel):
    """Structured Phase 5 roadmap readiness payload (no roadmap generated in Phase 4)."""

    target_career_id: str
    target_career_title: str
    daily_learning_minutes: int
    ordered_focus_categories: list[str]
    foundational_first_skills: list[str]
    assessments_needed_first: list[str]


class CareerRequirementsResponse(BaseModel):
    """Response for GET /api/v1/skill-gaps/{career_id}/requirements."""

    career_id: str
    career_title: str
    domain: str
    foundational_prerequisites: list[str]
    requirements: list[SkillRequirementDetail]


class SkillGapAnalysisResponse(BaseModel):
    """Comprehensive Phase 4 skill gap analysis response."""

    client_id: str
    snapshot_id: str | None = None
    generated_at: str
    trigger_source: str
    career_id: str
    career_title: str
    domain: str
    assessment_evidence_coverage: float
    career_preparation_progress: float
    evidence_sufficiency: Literal["insufficient", "partial", "strong"]
    explanation_engine: Literal["rule_based_deterministic", "hybrid_llm_enhanced"]
    ai_provider_active: bool
    ai_provider_label: str
    ai_mode: AIModeKind = "rule_based"
    ai_mode_label: str = "Rule-based analysis"
    ai_fallback_used: bool = False
    ai_personalized_summary: str | None = None
    ai_insights: SkillGapInsightsAIOutput | None = None
    ai_limitations: str | None = None
    counts_by_classification: dict[str, int]
    skills: list[SkillGapItem]
    missing_prerequisites: list[MissingPrerequisiteItem]
    learning_priorities: list[LearningPriorityItem]
    recommended_next_assessments: list[str]
    evidence_and_uncertainty_notes: list[str]
    roadmap_handoff: RoadmapHandoffPayload
    disclaimer: str


class SkillGapPrioritiesResponse(BaseModel):
    """Response for GET /api/v1/skill-gaps/{career_id}/priorities."""

    career_id: str
    career_title: str
    high_priorities: list[LearningPriorityItem]
    medium_priorities: list[LearningPriorityItem]
    low_priorities: list[LearningPriorityItem]
    roadmap_handoff: RoadmapHandoffPayload


class SkillGapHistoryEntry(BaseModel):
    """Historical snapshot summary of a skill gap analysis."""

    snapshot_id: str
    career_id: str
    career_title: str
    trigger_source: str
    career_preparation_progress: float
    assessment_evidence_coverage: float
    verified_gaps_count: int
    explanation_engine: str
    created_at: str


class SkillGapHistoryResponse(BaseModel):
    """Response for GET /api/v1/skill-gaps/history/list."""

    client_id: str
    history: list[SkillGapHistoryEntry]
