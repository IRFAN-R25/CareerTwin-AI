"""Orchestration service for Phase 6 Resume Analyzer with strict privacy & AI fallback."""

import logging
import uuid
from datetime import UTC, datetime
from typing import Any, Literal

from fastapi import status

from app.core.exceptions import AppError
from app.data.career_catalog import CAREERS_BY_ID
from app.repositories.resume_repository import (
    ResumeAnalysisRecord,
    ResumeRepositoryPort,
)
from app.schemas.resumes import (
    ResumeAnalysisResponse,
    ResumeHistoryEntry,
    ResumeHistoryResponse,
)
from app.services.ai_provider import (
    AIModeKind,
    AIOrchestrator,
    AIProviderError,
    AIProviderPort,
    AIRequestContext,
    ResumeAIOutput,
    UnconfiguredAIProvider,
    ai_mode_label,
    redact_pii_for_ai,
    sanitize_prompt_input,
)
from app.services.grounding import (
    retrieve_grounded_catalog_context,
    validate_cited_evidence_ids,
)
from app.services.resume_engine import analyze_resume_content
from app.services.resume_parser import extract_safe_resume_text

logger = logging.getLogger("careertwin.resumes")


class ResumeService:
    """Coordinates untrusted file extraction, career matching, AI fallback, and non-PII history."""

    def __init__(
        self,
        *,
        resume_repo: ResumeRepositoryPort,
        ai_provider: AIProviderPort | None = None,
        orchestrator: AIOrchestrator | None = None,
    ) -> None:
        self._resume_repo = resume_repo
        self._ai_provider: AIProviderPort = ai_provider or UnconfiguredAIProvider()
        self._orchestrator = orchestrator

    async def _maybe_enhance_resume_advice(
        self,
        *,
        user_id: str,
        career_id: str,
        analysis_payload: dict[str, Any],
        ai_resume_consent: bool,
        clean_jd: str,
    ) -> tuple[
        Literal["rule_based_deterministic", "hybrid_llm_enhanced"],
        bool,
        str,
        str | None,
        AIModeKind,
        str,
        bool,
        dict[str, Any] | None,
        str | None,
    ]:
        if not ai_resume_consent:
            return (
                "rule_based_deterministic",
                False,
                "Rule-Based Analysis (AI consent not selected for resume enhancement)",
                None,
                "rule_based",
                ai_mode_label("rule_based"),
                False,
                None,
                "User did not opt in to AI resume recommendations; "
                "deterministic keyword & section analysis used.",
            )

        if self._orchestrator is not None:
            allowed_ids = [f"career:{career_id}"]
            # Transmit ONLY PII-scrubbed skill tokens and redacted JD snippet (never raw text)
            redacted_jd = redact_pii_for_ai(clean_jd[:600]) if clean_jd else ""
            ctx = AIRequestContext(
                task_type="resume_analysis_recommendations",
                prompt_version="v2",
                parameters={
                    "career_id": career_id,
                    "career_title": analysis_payload["career_title"],
                    "keyword_coverage": analysis_payload["keyword_coverage_percentage"],
                    "matched_skills": analysis_payload["matched_skills"][:6],
                    "missing_keywords": analysis_payload["missing_keywords"][:5],
                    "incomplete_sections": analysis_payload["incomplete_sections"][:4],
                    "jd_focus_excerpt": redacted_jd,
                    "allowed_evidence_ids": allowed_ids,
                    "grounding_catalog": retrieve_grounded_catalog_context(
                        career_id=career_id,
                        allowed_evidence_ids=allowed_ids,
                    ),
                },
            )
            mode, validated, fallback_used, notice = await self._orchestrator.execute_grounded(
                user_id=user_id,
                context=ctx,
                schema_cls=ResumeAIOutput,
            )
            lbl = ai_mode_label(mode)
            if validated is not None:
                valid_cites, _ = validate_cited_evidence_ids(
                    validated.cited_evidence_ids, set(allowed_ids)
                )
                validated.cited_evidence_ids = valid_cites
                advice = f"{validated.summary} Priority edit: {validated.next_step}".strip()
                return (
                    "hybrid_llm_enhanced",
                    True,
                    lbl,
                    advice,
                    mode,
                    lbl,
                    fallback_used,
                    validated.model_dump(),
                    notice,
                )
            return (
                "rule_based_deterministic",
                False,
                notice or lbl,
                None,
                "rule_based",
                lbl,
                fallback_used,
                None,
                notice,
            )

        if not await self._ai_provider.is_ready():
            return (
                "rule_based_deterministic",
                False,
                "Rule-Based Resume Keyword Analyzer (no external LLM configured)",
                None,
                "rule_based",
                ai_mode_label("rule_based"),
                False,
                None,
                None,
            )

        try:
            ctx = AIRequestContext(
                task_type="resume_analysis_recommendations",
                prompt_version="v1",
                parameters={
                    "career_title": analysis_payload["career_title"],
                    "keyword_coverage": analysis_payload["keyword_coverage_percentage"],
                    "matched_skills": analysis_payload["matched_skills"][:6],
                    "missing_keywords": analysis_payload["missing_keywords"][:5],
                    "incomplete_sections": analysis_payload["incomplete_sections"][:4],
                },
            )
            resp = await self._ai_provider.generate_structured(ctx)
            advice = (
                f"{resp.content.get('summary', '')} "
                f"Priority edit: {resp.content.get('next_step', '')}"
            ).strip()
            is_sim = getattr(self._ai_provider, "is_simulated", False)
            mode_k: AIModeKind = "simulated_mock" if is_sim else "live_ai"
            lbl = ai_mode_label(mode_k)
            return ("hybrid_llm_enhanced", True, lbl, advice, mode_k, lbl, False, None, None)
        except (AIProviderError, NotImplementedError) as exc:
            logger.warning(
                "Optional AI resume advice fallback triggered",
                extra={"provider": self._ai_provider.provider_name, "error": str(exc)},
            )
            return (
                "rule_based_deterministic",
                False,
                "Rule-Based Resume Keyword Analyzer (LLM fallback to deterministic baseline)",
                None,
                "rule_based",
                ai_mode_label("rule_based"),
                True,
                None,
                "AI fallback to deterministic resume keyword matching.",
            )

    async def analyze_upload(
        self,
        *,
        client_id: str,
        career_id: str,
        job_description: str,
        filename: str | None,
        content_type: str | None,
        raw_bytes: bytes,
        ai_resume_consent: bool = False,
    ) -> ResumeAnalysisResponse:
        """Extract text in memory, analyze career/JD match, persist non-PII summary."""
        career = CAREERS_BY_ID.get(career_id)
        if career is None:
            raise AppError(
                message=f"Career '{career_id}' was not found.",
                code="CAREER_NOT_FOUND",
                status_code=status.HTTP_404_NOT_FOUND,
            )

        extracted = extract_safe_resume_text(
            filename=filename,
            content_type=content_type,
            raw_bytes=raw_bytes,
        )
        clean_jd = sanitize_prompt_input(job_description or "", max_length=4000)

        analyzed = analyze_resume_content(
            extracted_text=extracted.text,
            word_count=extracted.word_count,
            char_count=extracted.char_count,
            source_type=extracted.source_type,
            career=career,
            job_description=clean_jd,
        )

        (
            engine_mode,
            ai_active,
            ai_label,
            ai_advice,
            mode_kind,
            mode_lbl,
            fallback_used,
            ai_insights,
            ai_limitations,
        ) = await self._maybe_enhance_resume_advice(
            user_id=client_id,
            career_id=career.id,
            analysis_payload=analyzed,
            ai_resume_consent=ai_resume_consent,
            clean_jd=clean_jd,
        )

        now = datetime.now(UTC).isoformat()
        analysis_id = str(uuid.uuid4())
        payload: dict[str, Any] = {
            "analysis_id": analysis_id,
            "client_id": client_id,
            "analysis_engine": engine_mode,
            "ai_provider_active": ai_active,
            "ai_provider_label": ai_label,
            "ai_mode": mode_kind,
            "ai_mode_label": mode_lbl,
            "ai_fallback_used": fallback_used,
            "ai_consent_granted": ai_resume_consent,
            "ai_tailored_advice": ai_advice,
            "ai_insights": ai_insights,
            "ai_limitations": ai_limitations,
            "created_at": now,
            **analyzed,
        }

        self._resume_repo.save_analysis(
            ResumeAnalysisRecord(
                analysis_id=analysis_id,
                client_id=client_id,
                career_id=career.id,
                career_title=career.title,
                source_type=extracted.source_type,
                payload=payload,
                created_at=now,
            )
        )
        return ResumeAnalysisResponse(**payload)

    def get_history(self, *, client_id: str) -> ResumeHistoryResponse:
        """List sanitized resume analysis summaries for client_id."""
        rows = self._resume_repo.list_history(client_id)
        entries: list[ResumeHistoryEntry] = []
        for row in rows:
            p = row.payload
            imps = p.get("improvement_opportunities", [])
            entries.append(
                ResumeHistoryEntry(
                    analysis_id=row.analysis_id,
                    career_id=row.career_id,
                    career_title=row.career_title,
                    source_type=row.source_type,  # type: ignore[arg-type]
                    extracted_word_count=int(p.get("extracted_word_count", 0)),
                    keyword_coverage_percentage=float(p.get("keyword_coverage_percentage", 0.0)),
                    jd_keyword_overlap_percentage=p.get("jd_keyword_overlap_percentage"),
                    missing_keywords_count=len(p.get("missing_keywords", [])),
                    top_improvement=str(imps[0]) if imps else "Review matched skills.",
                    created_at=row.created_at,
                )
            )
        return ResumeHistoryResponse(client_id=client_id, history=entries)
