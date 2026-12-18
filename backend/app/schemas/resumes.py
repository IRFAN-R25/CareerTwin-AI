"""Pydantic schemas for Phase 6 Resume Analyzer."""

from typing import Literal

from pydantic import BaseModel

from app.services.ai_provider import AIModeKind, ResumeAIOutput


class ResumeAnalysisResponse(BaseModel):
    """Sanitized resume keyword and section analysis (raw file & PII never stored)."""

    analysis_id: str
    client_id: str
    career_id: str
    career_title: str
    source_type: Literal["pdf", "txt"]
    extracted_word_count: int
    extracted_char_count: int
    keyword_coverage_percentage: float
    jd_keyword_overlap_percentage: float | None = None
    matched_skills: list[str]
    missing_keywords: list[str]
    matched_jd_keywords: list[str]
    missing_jd_keywords: list[str]
    present_sections: list[str]
    incomplete_sections: list[str]
    improvement_opportunities: list[str]
    recommended_projects: list[str]
    recommended_learning_actions: list[str]
    analysis_engine: Literal["rule_based_deterministic", "hybrid_llm_enhanced"]
    ai_provider_active: bool
    ai_provider_label: str
    ai_mode: AIModeKind = "rule_based"
    ai_mode_label: str = "Rule-based analysis"
    ai_fallback_used: bool = False
    ai_consent_granted: bool = False
    ai_tailored_advice: str | None = None
    ai_insights: ResumeAIOutput | None = None
    ai_limitations: str | None = None
    privacy_notice: str
    disclaimer: str
    created_at: str


class ResumeHistoryEntry(BaseModel):
    """Sanitized summary record of a previous resume analysis."""

    analysis_id: str
    career_id: str
    career_title: str
    source_type: Literal["pdf", "txt"]
    extracted_word_count: int
    keyword_coverage_percentage: float
    jd_keyword_overlap_percentage: float | None = None
    missing_keywords_count: int
    top_improvement: str
    created_at: str


class ResumeHistoryResponse(BaseModel):
    """Response for GET /api/v1/resumes/history."""

    client_id: str
    history: list[ResumeHistoryEntry]
