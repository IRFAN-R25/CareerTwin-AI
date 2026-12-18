"""Pydantic schemas for Phase 6 Intelligent Mock Interview."""

from typing import Literal

from pydantic import BaseModel, Field

from app.services.ai_provider import AIModeKind, SemanticInterviewAIOutput

InterviewMode = Literal["technical", "hr"]


class StartInterviewRequest(BaseModel):
    """Request to start a career-personalized mock interview session."""

    career_id: str = Field(..., min_length=2, max_length=64, pattern=r"^[a-z0-9_]+$")
    mode: InterviewMode = "technical"


class InterviewQuestionView(BaseModel):
    """Single personalized interview question presented to the student."""

    question_id: str
    order_index: int
    mode: InterviewMode
    skill_focus: str
    difficulty: Literal["beginner", "intermediate", "advanced"]
    prompt: str
    personalization_reason: str
    evaluation_criteria: list[str]
    answered: bool = False


class SubmitInterviewAnswerRequest(BaseModel):
    """Student text submission for a single mock interview question."""

    question_id: str = Field(..., min_length=3, max_length=64, pattern=r"^[a-zA-Z0-9_-]+$")
    answer_text: str = Field(..., min_length=10, max_length=5000)


class CriterionEvaluationItem(BaseModel):
    """Transparent rubric breakdown for one interview criterion."""

    criterion: str
    met: bool
    detail: str


class InterviewAnswerEvaluation(BaseModel):
    """Structured per-question evaluation returned after submission."""

    question_id: str
    skill_focus: str
    prompt: str
    answer_word_count: int
    rubric_score: float
    matched_concepts: list[str]
    missing_concepts: list[str]
    criterion_breakdown: list[CriterionEvaluationItem]
    feedback_summary: str
    suggested_improvements: list[str]
    reference_answer: str
    ai_semantic_feedback: str | None = None
    semantic_feedback: SemanticInterviewAIOutput | None = None
    ai_mode: AIModeKind = "rule_based"
    ai_mode_label: str = "Rule-based analysis"
    ai_fallback_used: bool = False
    evaluation_engine: Literal["rule_based_deterministic", "hybrid_llm_enhanced"]
    limitation_note: str


class InterviewSessionDetail(BaseModel):
    """Complete active or completed mock interview session state."""

    session_id: str
    client_id: str
    career_id: str
    career_title: str
    mode: InterviewMode
    status: Literal["in_progress", "completed"]
    total_questions: int
    answered_count: int
    overall_rubric_score: float | None = None
    evaluation_engine: Literal["rule_based_deterministic", "hybrid_llm_enhanced"]
    ai_provider_active: bool
    ai_provider_label: str
    ai_mode: AIModeKind = "rule_based"
    ai_mode_label: str = "Rule-based analysis"
    ai_fallback_used: bool = False
    ai_limitations: str | None = None
    questions: list[InterviewQuestionView]
    evaluations: list[InterviewAnswerEvaluation]
    improvement_recommendations: list[str]
    disclaimer: str
    created_at: str
    completed_at: str | None = None


class InterviewHistoryEntry(BaseModel):
    """Summary entry for persisted mock interview history."""

    session_id: str
    career_id: str
    career_title: str
    mode: InterviewMode
    status: Literal["in_progress", "completed"]
    answered_count: int
    total_questions: int
    overall_rubric_score: float | None = None
    top_improvement: str
    evaluation_engine: str
    created_at: str
    completed_at: str | None = None


class InterviewHistoryResponse(BaseModel):
    """Response for GET /api/v1/interviews/history."""

    client_id: str
    history: list[InterviewHistoryEntry]
