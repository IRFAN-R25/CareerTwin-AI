"""Pydantic schemas for Phase 5 Adaptive Learning Roadmap."""

from typing import Literal

from pydantic import BaseModel, Field

from app.services.ai_provider import AIModeKind

RoadmapTaskType = Literal["Assessment", "Concept", "Practice", "Project", "Revision"]


class RoadmapTaskItem(BaseModel):
    """Single actionable learning or verification task inside a weekly milestone."""

    task_id: str
    week_number: int
    day_number: int
    title: str
    skill: str
    task_type: RoadmapTaskType
    estimated_minutes: int
    priority: Literal["high", "medium", "low"]
    learning_objectives: list[str]
    practical_exercise: str
    resource_guidance: list[str]
    reassessment_category: str | None = None
    completed: bool = False
    completed_at: str | None = None
    preserved_from_previous: bool = False
    adaptation_note: str | None = None
    completion_criterion: str | None = None
    ai_generated: bool = False


class RoadmapWeekPlan(BaseModel):
    """Weekly milestone grouping tasks sized to the student's daily time budget."""

    week_number: int
    week_label: str
    focus_theme: str
    total_minutes: int
    tasks: list[RoadmapTaskItem]


class RoadmapUpdateHistoryEntry(BaseModel):
    """Audit record explaining why and how the roadmap adapted."""

    version_number: int
    career_id: str
    career_title: str
    trigger_source: str
    change_summary: str
    reasons: list[str]
    created_at: str


class LearningRoadmapResponse(BaseModel):
    """Complete adaptive learning roadmap response."""

    client_id: str
    roadmap_id: str
    version_number: int
    career_id: str
    career_title: str
    domain: str
    daily_learning_minutes: int
    total_tasks: int
    completed_tasks: int
    completion_percentage: float
    estimated_total_minutes: int
    estimated_remaining_minutes: int
    explanation_engine: Literal["rule_based_deterministic", "hybrid_llm_enhanced"]
    ai_provider_active: bool
    ai_provider_label: str
    ai_mode: AIModeKind = "rule_based"
    ai_mode_label: str = "Rule-based analysis"
    ai_fallback_used: bool = False
    ai_personalized_summary: str | None = None
    ai_limitations: str | None = None
    adaptation_summary: str
    adaptation_reasons: list[str]
    weeks: list[RoadmapWeekPlan]
    history: list[RoadmapUpdateHistoryEntry]
    disclaimer: str


class GenerateRoadmapRequest(BaseModel):
    """Request body to generate or switch target career roadmap."""

    career_id: str = Field(..., min_length=2, max_length=64, pattern=r"^[a-z0-9_]+$")


class ToggleTaskRequest(BaseModel):
    """Request body to mark a roadmap task complete or incomplete."""

    completed: bool
    career_id: str | None = Field(
        default=None, min_length=2, max_length=64, pattern=r"^[a-z0-9_]+$"
    )


class RoadmapHistoryResponse(BaseModel):
    """Response for GET /api/v1/roadmaps/history."""

    client_id: str
    history: list[RoadmapUpdateHistoryEntry]
