"""Pydantic schemas for the Phase 2 Intelligent Skill Assessment Engine."""

from typing import Literal

from pydantic import BaseModel, Field, model_validator

from app.data.question_models import CategorySlug, DifficultyLevel


class AssessmentSummary(BaseModel):
    """Public assessment catalog item (never exposes questions or answers)."""

    id: str
    title: str
    category: str
    category_group: str
    description: str
    question_count: int
    estimated_minutes: int
    available_question_pool: int
    instructions: list[str]


class AssessmentCatalogResponse(BaseModel):
    """Response for GET /api/v1/assessments."""

    assessments: list[AssessmentSummary]
    total_curated_questions: int
    evaluation_method: str = "Rule-based deterministic adaptive engine (non-ML)"


class StartAssessmentRequest(BaseModel):
    """Request payload for starting an adaptive assessment session."""

    assessment_id: str = Field(..., min_length=2, max_length=64, pattern=r"^[a-z0-9_]+$")
    starting_level: DifficultyLevel = "beginner"


class ActiveQuestionPayload(BaseModel):
    """Question payload delivered during an active session (omits correct_index & explanation)."""

    question_id: str
    category: CategorySlug
    category_label: str
    difficulty: DifficultyLevel
    prompt: str
    options: list[str] = Field(..., min_length=4, max_length=4)
    skill_tags: list[str]
    question_number: int = Field(..., ge=1)
    total_questions: int = Field(..., ge=1)


class StartAssessmentResponse(BaseModel):
    """Response returned when an assessment session starts."""

    session_id: str
    session_token: str
    assessment_id: str
    assessment_title: str
    starting_level: DifficultyLevel
    current_difficulty: DifficultyLevel
    total_questions: int
    instructions: list[str]
    first_question: ActiveQuestionPayload


class NextQuestionResponse(BaseModel):
    """Response for GET /api/v1/assessments/sessions/{session_id}/next-question."""

    session_id: str
    status: Literal["active", "completed"]
    current_difficulty: DifficultyLevel
    answered_count: int
    total_questions: int
    question: ActiveQuestionPayload | None = None


class SubmitAnswerRequest(BaseModel):
    """Request body for submitting or skipping the current question."""

    question_id: str = Field(..., min_length=3, max_length=64, pattern=r"^[a-z0-9-]+$")
    selected_index: int | None = Field(default=None, ge=0, le=3)
    skipped: bool = False

    @model_validator(mode="after")
    def validate_choice_consistency(self) -> "SubmitAnswerRequest":
        """Ensure non-skipped answers supply a valid option index and skipped omits it."""
        if not self.skipped and self.selected_index is None:
            raise ValueError("selected_index (0-3) is required unless skipped is true.")
        if self.skipped and self.selected_index is not None:
            raise ValueError("selected_index must be null when skipped is true.")
        return self


class SubmitAnswerResponse(BaseModel):
    """Adaptive progression response after submitting an answer (no answer key leaked)."""

    session_id: str
    question_id: str
    accepted: bool = True
    skipped: bool
    previous_difficulty: DifficultyLevel
    next_difficulty: DifficultyLevel
    difficulty_changed: bool
    adjustment_reason: str
    answered_count: int
    total_questions: int
    ready_to_complete: bool
    next_question: ActiveQuestionPayload | None = None


class TopicBreakdownItem(BaseModel):
    """Per-category diagnostic breakdown."""

    category: str
    category_label: str
    attempted: int
    answered: int
    correct: int
    skipped: int
    accuracy: float
    weighted_score: float
    highest_difficulty_cleared: str
    status: str


class SkillEvidenceItem(BaseModel):
    """Strongest or weakest skill entry with concrete evidence."""

    skill: str
    category: str
    score: float
    evidence: str


class RecommendedTopicItem(BaseModel):
    """Recommended improvement topic with explicit reasoning."""

    topic: str
    category: str
    priority: str
    reason: str


class DifficultyProgressionPoint(BaseModel):
    """Single step in session difficulty progression."""

    step: int
    question_id: str
    category: str
    difficulty: DifficultyLevel
    outcome: Literal["correct", "incorrect", "skipped"]
    next_difficulty: DifficultyLevel
    reason: str


class QuestionReviewItem(BaseModel):
    """Post-completion question review including authoritative answer & explanation."""

    question_id: str
    question_order: int
    category: str
    category_label: str
    difficulty: DifficultyLevel
    prompt: str
    options: list[str]
    selected_index: int | None
    skipped: bool
    is_correct: bool
    correct_index: int
    explanation: str
    skill_tags: list[str]


class AssessmentResultResponse(BaseModel):
    """Comprehensive completed assessment result payload."""

    session_id: str
    assessment_id: str
    assessment_title: str
    starting_level: DifficultyLevel
    completed_at: str
    overall_score: float
    raw_accuracy: float
    completion_rate: float
    questions_planned: int
    questions_delivered: int
    questions_answered: int
    questions_correct: int
    questions_skipped: int
    is_incomplete: bool
    demonstrated_level: str
    evidence_sufficiency: Literal["insufficient", "moderate", "sufficient"]
    evaluation_method: str
    topic_breakdown: list[TopicBreakdownItem]
    strongest_skills: list[SkillEvidenceItem]
    weakest_skills: list[SkillEvidenceItem]
    recommended_topics: list[RecommendedTopicItem]
    evidence_and_limitations: list[str]
    difficulty_progression: list[DifficultyProgressionPoint]
    question_reviews: list[QuestionReviewItem]
    disclaimer: str


class AssessmentHistoryEntry(BaseModel):
    """Single historical completed assessment entry for a client."""

    session_id: str
    assessment_id: str
    assessment_title: str
    overall_score: float
    raw_accuracy: float
    demonstrated_level: str
    evidence_sufficiency: str
    questions_answered: int
    questions_planned: int
    is_incomplete: bool
    completed_at: str


class AssessmentHistoryResponse(BaseModel):
    """Response for GET /api/v1/assessments/history."""

    client_id: str
    sessions: list[AssessmentHistoryEntry]


class SkillProfileCategoryEntry(BaseModel):
    """Structured proficiency record for one of the 8 skill categories."""

    category: str
    category_label: str
    group: str
    status: str
    proficiency_score: float | None
    assessments_count: int
    questions_answered: int
    questions_correct: int


class StudentSkillProfileResponse(BaseModel):
    """Response for GET /api/v1/skills/profile."""

    client_id: str
    assessments_completed: int
    categories_assessed: int
    total_categories: int
    overall_mastery_score: float | None
    strongest_categories: list[str]
    focus_categories: list[str]
    skills: list[SkillProfileCategoryEntry]
    evaluation_method: str
    disclaimer: str
