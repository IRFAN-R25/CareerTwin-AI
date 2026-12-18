"""Pydantic schemas for Phase 8 AI Telemetry and Personalized Career Mentor."""

from typing import Any, Literal

from pydantic import BaseModel, Field

from app.services.ai_provider import AIModeKind


class AIStatusResponse(BaseModel):
    """Non-sensitive AI orchestration runtime status and budget configuration."""

    provider: str
    mode: AIModeKind
    mode_label: str
    is_live_ai: bool
    is_simulated: bool
    model: str
    daily_limit: int
    requests_today: int
    feature_flags: dict[str, bool]
    limitations: str


class AIUsageSummaryResponse(BaseModel):
    """Per-user non-PII AI usage telemetry summary."""

    total_requests: int
    requests_today: int
    daily_limit: int
    fallback_events: int
    reported_input_tokens: int | None = None
    reported_output_tokens: int | None = None
    estimated_cost_usd: float | None = None
    requests_by_feature: dict[str, int]


class MentorChatRequest(BaseModel):
    """Validated user question for Career Mentor."""

    message: str = Field(..., min_length=2, max_length=1500)
    conversation_id: str | None = Field(default=None, pattern=r"^[a-f0-9-]{36}$")


class MentorEvidenceItem(BaseModel):
    """Verified internal evidence reference attached to a mentor reply."""

    evidence_id: str
    label: str


class MentorMessageView(BaseModel):
    """Single rendered chat message inside a Mentor conversation."""

    message_id: str
    role: Literal["user", "assistant"]
    content: str
    ai_mode: AIModeKind
    mode_label: str
    cited_evidence: list[MentorEvidenceItem]
    limitations: str
    fallback_used: bool = False
    created_at: str


class MentorChatResponse(BaseModel):
    """Completed Career Mentor exchange response."""

    conversation_id: str
    title: str
    user_message: MentorMessageView
    assistant_message: MentorMessageView
    suggested_follow_ups: list[str]
    advisory_only_notice: str


class MentorConversationSummary(BaseModel):
    """Summary item for listing a student's Career Mentor conversations."""

    conversation_id: str
    title: str
    created_at: str
    updated_at: str


class MentorConversationListResponse(BaseModel):
    """Response for GET /api/v1/mentor/conversations."""

    conversations: list[MentorConversationSummary]


class MentorConversationDetail(BaseModel):
    """Full Career Mentor thread and student context snapshot."""

    conversation_id: str
    title: str
    messages: list[MentorMessageView]
    suggested_starters: list[str]
    intelligence_snapshot: dict[str, Any]
    created_at: str
    updated_at: str


class DeleteConversationResponse(BaseModel):
    """Confirmation payload after deleting a Mentor conversation."""

    deleted: bool
    conversation_id: str
