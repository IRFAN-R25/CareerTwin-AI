"""Business orchestration for Phase 4 Skill Gap Analysis and dynamic recalculation."""

import logging
import uuid
from datetime import UTC, datetime
from typing import Any, Literal

from fastapi import status

from app.core.exceptions import AppError
from app.data.career_catalog import CAREERS_BY_ID
from app.data.question_models import CATEGORY_DEFINITIONS
from app.repositories.assessment_repository import AssessmentRepositoryPort
from app.repositories.career_repository import CareerRepositoryPort
from app.repositories.skill_gap_repository import (
    SkillGapRepositoryPort,
    SkillGapSnapshotRecord,
)
from app.schemas.skill_gaps import (
    CareerRequirementsResponse,
    LearningPriorityItem,
    RoadmapHandoffPayload,
    SkillGapAnalysisResponse,
    SkillGapHistoryEntry,
    SkillGapHistoryResponse,
    SkillGapPrioritiesResponse,
    SkillRequirementDetail,
)
from app.services.adaptive_engine import aggregate_skill_profile
from app.services.ai_provider import (
    AIModeKind,
    AIOrchestrator,
    AIProviderError,
    AIProviderPort,
    AIRequestContext,
    SkillGapInsightsAIOutput,
    UnconfiguredAIProvider,
    ai_mode_label,
)
from app.services.grounding import (
    retrieve_grounded_catalog_context,
    validate_cited_evidence_ids,
)
from app.services.skill_gap_engine import evaluate_career_skill_gap

logger = logging.getLogger("careertwin.skill_gaps")


class SkillGapService:
    """Coordinates career skill gap analysis, AI optional explanations, and persistence."""

    def __init__(
        self,
        *,
        gap_repo: SkillGapRepositoryPort,
        career_repo: CareerRepositoryPort,
        assessment_repo: AssessmentRepositoryPort,
        ai_provider: AIProviderPort | None = None,
        orchestrator: AIOrchestrator | None = None,
    ) -> None:
        self._gap_repo = gap_repo
        self._career_repo = career_repo
        self._assessment_repo = assessment_repo
        self._ai_provider: AIProviderPort = ai_provider or UnconfiguredAIProvider()
        self._orchestrator = orchestrator

    def _get_skill_profile_dict(self, client_id: str) -> dict[str, Any]:
        stored = self._assessment_repo.get_skill_profile(client_id)
        if stored is not None:
            return stored
        results = self._assessment_repo.list_client_results(client_id)
        return aggregate_skill_profile(
            client_id=client_id,
            completed_results=[r.summary for r in results],
        )

    def get_career_requirements(self, *, career_id: str) -> CareerRequirementsResponse:
        """Return detailed weighted requirements, tiers, and prerequisites for a career."""
        career = CAREERS_BY_ID.get(career_id)
        if career is None:
            raise AppError(
                message=f"Career '{career_id}' was not found.",
                code="CAREER_NOT_FOUND",
                status_code=status.HTTP_404_NOT_FOUND,
            )

        requirements = [
            SkillRequirementDetail(
                skill=req.skill,
                weight=req.weight,
                tier=req.tier,
                required_proficiency=req.required_proficiency,
                assessment_category=req.assessment_category,
                assessment_category_label=(
                    CATEGORY_DEFINITIONS[req.assessment_category].label
                    if req.assessment_category
                    else None
                ),
                is_framework_specific=req.is_framework_specific,
                prerequisites=list(req.prerequisites),
                why_it_matters=req.why_it_matters,
            )
            for req in career.required_technical_skills
        ]
        return CareerRequirementsResponse(
            career_id=career.id,
            career_title=career.title,
            domain=career.domain,
            foundational_prerequisites=list(career.foundational_prerequisites),
            requirements=requirements,
        )

    async def _maybe_enhance_gap_summary(
        self,
        *,
        user_id: str,
        gap_payload: dict[str, Any],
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
        if self._orchestrator is not None:
            allowed_ids = [
                f"career:{gap_payload['career_id']}",
                *[f"skill:{p['skill']}" for p in gap_payload["learning_priorities"][:4]],
            ]
            ctx = AIRequestContext(
                task_type="skill_gap_explanation",
                prompt_version="v2",
                parameters={
                    "career_id": gap_payload["career_id"],
                    "career_title": gap_payload["career_title"],
                    "preparation_progress": gap_payload["career_preparation_progress"],
                    "evidence_coverage": gap_payload["assessment_evidence_coverage"],
                    "top_priorities": [p["skill"] for p in gap_payload["learning_priorities"][:4]],
                    "allowed_evidence_ids": allowed_ids,
                    "grounding_catalog": retrieve_grounded_catalog_context(
                        career_id=str(gap_payload["career_id"]),
                        allowed_evidence_ids=allowed_ids,
                    ),
                },
            )
            mode, validated, fallback_used, notice = await self._orchestrator.execute_grounded(
                user_id=user_id,
                context=ctx,
                schema_cls=SkillGapInsightsAIOutput,
            )
            lbl = ai_mode_label(mode)
            if validated is not None:
                valid_cites, _ = validate_cited_evidence_ids(
                    validated.cited_evidence_ids, set(allowed_ids)
                )
                validated.cited_evidence_ids = valid_cites
                summary = f"{validated.priority_summary} {validated.reassessment_strategy}".strip()
                return (
                    "hybrid_llm_enhanced",
                    True,
                    lbl,
                    summary,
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
                "Rule-Based Skill Gap Engine (no external LLM configured)",
                None,
                "rule_based",
                ai_mode_label("rule_based"),
                False,
                None,
                None,
            )

        try:
            ctx = AIRequestContext(
                task_type="skill_gap_explanation",
                prompt_version="v1",
                parameters={
                    "career_title": gap_payload["career_title"],
                    "preparation_progress": gap_payload["career_preparation_progress"],
                    "evidence_coverage": gap_payload["assessment_evidence_coverage"],
                    "top_priorities": [
                        p["skill"] for p in gap_payload["learning_priorities"][:3]
                    ],
                },
            )
            resp = await self._ai_provider.generate_structured(ctx)
            summary = (
                f"{resp.content.get('priority_summary', resp.content.get('summary', ''))} "
                f"{resp.content.get('next_step', '')}"
            ).strip()
            is_sim = getattr(self._ai_provider, "is_simulated", False)
            mode_k: AIModeKind = "simulated_mock" if is_sim else "live_ai"
            lbl = ai_mode_label(mode_k)
            return ("hybrid_llm_enhanced", True, lbl, summary, mode_k, lbl, False, None, None)
        except (AIProviderError, NotImplementedError) as exc:
            logger.warning(
                "Optional AI skill gap summary fallback triggered",
                extra={"provider": self._ai_provider.provider_name, "error": str(exc)},
            )
            return (
                "rule_based_deterministic",
                False,
                "Rule-Based Skill Gap Engine (LLM fallback to deterministic baseline)",
                None,
                "rule_based",
                ai_mode_label("rule_based"),
                True,
                None,
                "AI provider failed; fell back to deterministic skill gap calculations.",
            )

    async def recalculate_skill_gap(
        self,
        *,
        client_id: str,
        career_id: str,
        trigger_source: str = "manual_refresh",
    ) -> SkillGapAnalysisResponse:
        """Compute career-specific skill gaps from live profile + assessments and persist."""
        career = CAREERS_BY_ID.get(career_id)
        if career is None:
            raise AppError(
                message=f"Career '{career_id}' was not found.",
                code="CAREER_NOT_FOUND",
                status_code=status.HTTP_404_NOT_FOUND,
            )

        profile_record = self._career_repo.get_career_profile(client_id)
        profile_data = profile_record.profile if profile_record else None
        skill_profile = self._get_skill_profile_dict(client_id)

        evaluated = evaluate_career_skill_gap(
            career,
            profile=profile_data,
            skill_profile=skill_profile,
        )

        (
            engine_mode,
            ai_active,
            ai_label,
            ai_summary,
            mode_kind,
            mode_lbl,
            fallback_used,
            ai_insights,
            ai_limitations,
        ) = await self._maybe_enhance_gap_summary(user_id=client_id, gap_payload=evaluated)

        now = datetime.now(UTC).isoformat()
        snapshot_id = str(uuid.uuid4())
        assessments_completed = int(skill_profile.get("assessments_completed", 0))

        full_payload: dict[str, Any] = {
            "client_id": client_id,
            "snapshot_id": snapshot_id,
            "generated_at": now,
            "trigger_source": trigger_source,
            "explanation_engine": engine_mode,
            "ai_provider_active": ai_active,
            "ai_provider_label": ai_label,
            "ai_mode": mode_kind,
            "ai_mode_label": mode_lbl,
            "ai_fallback_used": fallback_used,
            "ai_personalized_summary": ai_summary,
            "ai_insights": ai_insights,
            "ai_limitations": ai_limitations,
            "_assessments_completed": assessments_completed,
            **evaluated,
        }

        verified_gaps_count = int(
            evaluated["counts_by_classification"].get("verified_skill_gap", 0)
        )
        self._gap_repo.save_snapshot(
            SkillGapSnapshotRecord(
                snapshot_id=snapshot_id,
                client_id=client_id,
                career_id=career.id,
                career_title=career.title,
                trigger_source=trigger_source,
                career_preparation_progress=float(evaluated["career_preparation_progress"]),
                assessment_evidence_coverage=float(evaluated["assessment_evidence_coverage"]),
                verified_gaps_count=verified_gaps_count,
                explanation_engine=engine_mode,
                payload=full_payload,
                created_at=now,
            )
        )

        return SkillGapAnalysisResponse(**full_payload)

    async def get_skill_gap_analysis(
        self,
        *,
        client_id: str,
        career_id: str,
    ) -> SkillGapAnalysisResponse:
        """Return synchronized gap analysis, recalculating on profile or assessment changes."""
        if career_id not in CAREERS_BY_ID:
            raise AppError(
                message=f"Career '{career_id}' was not found.",
                code="CAREER_NOT_FOUND",
                status_code=status.HTTP_404_NOT_FOUND,
            )

        latest = self._gap_repo.get_latest_snapshot(client_id, career_id)
        profile_record = self._career_repo.get_career_profile(client_id)
        skill_profile = self._get_skill_profile_dict(client_id)
        latest_assessment_list = self._assessment_repo.list_client_results(client_id)
        latest_assessment_time = (
            latest_assessment_list[0].created_at if latest_assessment_list else None
        )

        profile_newer = bool(
            latest and profile_record and profile_record.updated_at > latest.created_at
        )
        assessment_newer = bool(
            latest and latest_assessment_time and latest_assessment_time > latest.created_at
        )
        count_changed = bool(
            latest
            and int(latest.payload.get("_assessments_completed", -1))
            != int(skill_profile.get("assessments_completed", 0))
        )

        if latest is None or profile_newer or assessment_newer or count_changed:
            trigger = (
                "assessment_updated"
                if (assessment_newer or count_changed)
                else ("profile_updated" if profile_newer else "career_selected")
            )
            return await self.recalculate_skill_gap(
                client_id=client_id,
                career_id=career_id,
                trigger_source=trigger,
            )

        return SkillGapAnalysisResponse(**latest.payload)

    async def get_learning_priorities(
        self,
        *,
        client_id: str,
        career_id: str,
    ) -> SkillGapPrioritiesResponse:
        """Return grouped High/Medium/Low learning priorities and Phase 5 handoff."""
        analysis = await self.get_skill_gap_analysis(client_id=client_id, career_id=career_id)
        high = [p for p in analysis.learning_priorities if p.priority == "high"]
        medium = [p for p in analysis.learning_priorities if p.priority == "medium"]
        low = [p for p in analysis.learning_priorities if p.priority == "low"]
        return SkillGapPrioritiesResponse(
            career_id=analysis.career_id,
            career_title=analysis.career_title,
            high_priorities=[LearningPriorityItem(**p.model_dump()) for p in high],
            medium_priorities=[LearningPriorityItem(**p.model_dump()) for p in medium],
            low_priorities=[LearningPriorityItem(**p.model_dump()) for p in low],
            roadmap_handoff=RoadmapHandoffPayload(**analysis.roadmap_handoff.model_dump()),
        )

    def get_history(
        self,
        *,
        client_id: str,
        career_id: str | None = None,
    ) -> SkillGapHistoryResponse:
        """List historical skill gap calculations for client_id."""
        rows = self._gap_repo.list_history(client_id, career_id=career_id)
        return SkillGapHistoryResponse(
            client_id=client_id,
            history=[
                SkillGapHistoryEntry(
                    snapshot_id=row.snapshot_id,
                    career_id=row.career_id,
                    career_title=row.career_title,
                    trigger_source=row.trigger_source,
                    career_preparation_progress=row.career_preparation_progress,
                    assessment_evidence_coverage=row.assessment_evidence_coverage,
                    verified_gaps_count=row.verified_gaps_count,
                    explanation_engine=row.explanation_engine,
                    created_at=row.created_at,
                )
                for row in rows
            ],
        )
