"""Business orchestration for student career profiles, catalog, recommendations, and comparison."""

import logging
import uuid
from contextlib import nullcontext
from datetime import UTC, datetime
from typing import Any, Literal

from fastapi import status

from app.core.exceptions import AppError
from app.data.career_catalog import CAREER_CATALOG, CAREERS_BY_ID, CareerProfileEntry
from app.repositories.assessment_repository import AssessmentRepositoryPort
from app.repositories.career_repository import (
    CareerRepositoryPort,
    RecommendationSnapshotRecord,
)
from app.repositories.postgres_repositories import postgres_user_tx_scope
from app.schemas.careers import (
    CareerCatalogResponse,
    CareerCompareResponse,
    CareerDetailResponse,
    CareerRecommendationItem,
    CareerSkillWeightView,
    CareerSummaryView,
    RecommendationHistoryEntry,
    RecommendationHistoryResponse,
    RecommendationListResponse,
    SavedCareerEntry,
    SavedCareersResponse,
    StudentCareerProfileRequest,
    StudentCareerProfileResponse,
)
from app.services.adaptive_engine import aggregate_skill_profile
from app.services.ai_provider import (
    AIModeKind,
    AIOrchestrator,
    AIProviderError,
    AIProviderPort,
    AIRequestContext,
    CareerInsightsAIOutput,
    UnconfiguredAIProvider,
    ai_mode_label,
)
from app.services.grounding import (
    retrieve_grounded_catalog_context,
    validate_alternative_careers,
    validate_cited_evidence_ids,
)
from app.services.recommendation_engine import (
    RECOMMENDATION_DISCLAIMER,
    generate_ranked_recommendations,
    score_career_for_student,
)

logger = logging.getLogger("careertwin.careers")


class CareerService:
    """Coordinates student profiles, career knowledge base, and hybrid recommendations."""

    def __init__(
        self,
        *,
        career_repo: CareerRepositoryPort,
        assessment_repo: AssessmentRepositoryPort,
        ai_provider: AIProviderPort | None = None,
        orchestrator: AIOrchestrator | None = None,
    ) -> None:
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

    def _get_verified_skill_labels(self, skill_profile: dict[str, Any]) -> list[str]:
        verified: list[str] = []
        for entry in skill_profile.get("skills", []):
            if not isinstance(entry, dict):
                continue
            score = entry.get("proficiency_score")
            answered = int(entry.get("questions_answered", 0))
            if score is not None and answered > 0:
                verified.append(f"{entry['category_label']} ({score}%)")
        return verified

    def get_profile(self, *, client_id: str) -> StudentCareerProfileResponse:
        """Return student career profile plus verified assessment skill labels."""
        record = self._career_repo.get_career_profile(client_id)
        skill_profile = self._get_skill_profile_dict(client_id)
        verified_labels = self._get_verified_skill_labels(skill_profile)

        if record is None:
            return StudentCareerProfileResponse(
                client_id=client_id,
                configured=False,
                department="",
                academic_year="",
                self_reported_skills=[],
                assessment_verified_skills=verified_labels,
                career_interests=[],
                preferred_roles=[],
                experience_level="beginner",
                daily_learning_minutes=60,
                short_term_goal="",
                long_term_goal="",
                updated_at=None,
            )

        data = record.profile
        return StudentCareerProfileResponse(
            client_id=client_id,
            configured=True,
            department=str(data.get("department", "")),
            academic_year=str(data.get("academic_year", "")),
            self_reported_skills=list(data.get("self_reported_skills", [])),
            assessment_verified_skills=verified_labels,
            career_interests=list(data.get("career_interests", [])),
            preferred_roles=list(data.get("preferred_roles", [])),
            experience_level=data.get("experience_level", "beginner"),
            daily_learning_minutes=int(data.get("daily_learning_minutes", 60)),
            short_term_goal=str(data.get("short_term_goal", "")),
            long_term_goal=str(data.get("long_term_goal", "")),
            updated_at=record.updated_at,
        )

    async def upsert_profile(
        self,
        *,
        client_id: str,
        payload: StudentCareerProfileRequest,
    ) -> StudentCareerProfileResponse:
        """Persist validated career profile and refresh recommendation snapshot."""
        saved_rec = self._career_repo.upsert_career_profile(client_id, payload.model_dump())
        await self.refresh_recommendations(
            client_id=client_id,
            trigger_source="profile_updated",
            preloaded_profile=saved_rec,
        )
        skill_profile = self._get_skill_profile_dict(client_id)
        verified_labels = self._get_verified_skill_labels(skill_profile)
        return StudentCareerProfileResponse(
            client_id=client_id,
            configured=True,
            department=payload.department,
            academic_year=payload.academic_year,
            self_reported_skills=list(payload.self_reported_skills),
            assessment_verified_skills=verified_labels,
            career_interests=list(payload.career_interests),
            preferred_roles=list(payload.preferred_roles),
            experience_level=payload.experience_level,
            daily_learning_minutes=payload.daily_learning_minutes,
            short_term_goal=payload.short_term_goal,
            long_term_goal=payload.long_term_goal,
            updated_at=saved_rec.updated_at,
        )

    def list_careers(
        self,
        *,
        client_id: str,
        domain: str | None = None,
        search: str | None = None,
    ) -> CareerCatalogResponse:
        """Return curated 15-career catalog with optional filtering."""
        saved_ids = {row.career_id for row in self._career_repo.list_saved_careers(client_id)}
        query = (search or "").strip().lower()
        domain_filter = (domain or "").strip().lower()

        items: list[CareerSummaryView] = []
        for entry in CAREER_CATALOG:
            if domain_filter and domain_filter != "all" and entry.domain.lower() != domain_filter:
                continue
            if query:
                searchable = " ".join(
                    [
                        entry.title,
                        entry.domain,
                        entry.description,
                        *(req.skill for req in entry.required_technical_skills),
                    ]
                ).lower()
                if query not in searchable:
                    continue

            items.append(
                CareerSummaryView(
                    id=entry.id,
                    title=entry.title,
                    domain=entry.domain,
                    description=entry.description,
                    required_technical_skills=[
                        CareerSkillWeightView(
                            skill=req.skill,
                            weight=req.weight,
                            assessment_category=req.assessment_category,
                        )
                        for req in entry.required_technical_skills
                    ],
                    relevant_soft_skills=list(entry.relevant_soft_skills),
                    foundational_prerequisites=list(entry.foundational_prerequisites),
                    learning_objectives=list(entry.learning_objectives),
                    is_saved=entry.id in saved_ids,
                )
            )
        return CareerCatalogResponse(careers=items, total_count=len(items))

    def _build_career_detail(
        self,
        entry: CareerProfileEntry,
        *,
        profile: dict[str, Any] | None,
        skill_profile: dict[str, Any],
        saved_ids: set[str],
        rank_lookup: dict[str, int],
    ) -> CareerDetailResponse:
        scored = score_career_for_student(
            entry,
            profile=profile,
            skill_profile=skill_profile,
        )
        scored["rank"] = rank_lookup.get(entry.id, 0)
        scored["is_saved"] = entry.id in saved_ids

        return CareerDetailResponse(
            id=entry.id,
            title=entry.title,
            domain=entry.domain,
            description=entry.description,
            required_technical_skills=[
                CareerSkillWeightView(
                    skill=req.skill,
                    weight=req.weight,
                    assessment_category=req.assessment_category,
                )
                for req in entry.required_technical_skills
            ],
            relevant_soft_skills=list(entry.relevant_soft_skills),
            foundational_prerequisites=list(entry.foundational_prerequisites),
            typical_responsibilities=list(entry.typical_responsibilities),
            beginner_projects=list(entry.beginner_projects),
            learning_objectives=list(entry.learning_objectives),
            is_saved=entry.id in saved_ids,
            personalized_alignment=CareerRecommendationItem(**scored),
        )

    def get_career_detail(self, *, client_id: str, career_id: str) -> CareerDetailResponse:
        """Return full blueprint and personalized alignment for one career."""
        entry = CAREERS_BY_ID.get(career_id)
        if entry is None:
            raise AppError(
                message=f"Career '{career_id}' was not found in the curated catalog.",
                code="CAREER_NOT_FOUND",
                status_code=status.HTTP_404_NOT_FOUND,
            )

        profile_record = self._career_repo.get_career_profile(client_id)
        profile_data = profile_record.profile if profile_record else None
        skill_profile = self._get_skill_profile_dict(client_id)
        saved_ids = {row.career_id for row in self._career_repo.list_saved_careers(client_id)}
        ranked = generate_ranked_recommendations(
            profile=profile_data,
            skill_profile=skill_profile,
            saved_career_ids=saved_ids,
        )
        rank_lookup = {str(item["career_id"]): int(item["rank"]) for item in ranked}

        return self._build_career_detail(
            entry,
            profile=profile_data,
            skill_profile=skill_profile,
            saved_ids=saved_ids,
            rank_lookup=rank_lookup,
        )

    def compare_careers(
        self, *, client_id: str, career_ids: list[str]
    ) -> CareerCompareResponse:
        """Compare 2-3 careers side-by-side for a student."""
        unique_ids = list(dict.fromkeys(career_ids))
        if len(unique_ids) < 2:
            raise AppError(
                message="Select at least 2 distinct careers to compare.",
                code="INVALID_COMPARISON_SELECTION",
                status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            )

        entries: list[CareerProfileEntry] = []
        for cid in unique_ids:
            entry = CAREERS_BY_ID.get(cid)
            if entry is None:
                raise AppError(
                    message=f"Career '{cid}' was not found.",
                    code="CAREER_NOT_FOUND",
                    status_code=status.HTTP_404_NOT_FOUND,
                )
            entries.append(entry)

        profile_record = self._career_repo.get_career_profile(client_id)
        profile_data = profile_record.profile if profile_record else None
        skill_profile = self._get_skill_profile_dict(client_id)
        saved_ids = {row.career_id for row in self._career_repo.list_saved_careers(client_id)}
        ranked = generate_ranked_recommendations(
            profile=profile_data,
            skill_profile=skill_profile,
            saved_career_ids=saved_ids,
        )
        rank_lookup = {str(item["career_id"]): int(item["rank"]) for item in ranked}

        details = [
            self._build_career_detail(
                entry,
                profile=profile_data,
                skill_profile=skill_profile,
                saved_ids=saved_ids,
                rank_lookup=rank_lookup,
            )
            for entry in entries
        ]

        notes: list[str] = []
        aligned_with_scores = [
            (d.title, d.personalized_alignment.alignment_score)
            for d in details
            if d.personalized_alignment is not None
        ]
        if aligned_with_scores:
            top_align = max(score for _, score in aligned_with_scores)
            tied_align = [title for title, score in aligned_with_scores if score == top_align]
            if len(tied_align) == 1:
                notes.append(
                    f"Highest current alignment among compared options: {tied_align[0]} "
                    f"({top_align}%)."
                )
            else:
                notes.append(
                    f"Tied for highest current alignment ({top_align}%): "
                    f"{', '.join(tied_align)}."
                )

        evidence_with_scores = [
            (d.title, d.personalized_alignment.evidence_coverage)
            for d in details
            if d.personalized_alignment is not None
        ]
        if evidence_with_scores:
            top_ev = max(cov for _, cov in evidence_with_scores)
            tied_ev = [title for title, cov in evidence_with_scores if cov == top_ev]
            if len(tied_ev) == 1:
                notes.append(
                    f"Strongest assessment evidence coverage: {tied_ev[0]} ({top_ev}%)."
                )
            else:
                notes.append(
                    f"Tied assessment evidence coverage ({top_ev}%): {', '.join(tied_ev)}."
                )

        return CareerCompareResponse(compared_careers=details, comparison_notes=notes)

    async def _maybe_enhance_with_ai(
        self,
        *,
        user_id: str,
        recommendations: list[dict[str, Any]],
        profile: dict[str, Any] | None,
    ) -> tuple[
        Literal["rule_based_deterministic", "hybrid_llm_enhanced"],
        bool,
        str,
        AIModeKind,
        str,
        bool,
        str | None,
    ]:
        if self._orchestrator is not None:
            mode: AIModeKind = "rule_based"
            fallback_any = False
            notice_msg: str | None = None
            enhanced_any = False
            max_ai_careers = 1 if self._orchestrator.current_mode() == "live_ai" else 3
            for item in recommendations[:max_ai_careers]:
                allowed_ids = [
                    f"career:{item['career_id']}",
                    "profile:self_reported",
                    *[f"skill:{s}" for s in item.get("verified_matched_skills", [])[:4]],
                    *[f"assessment:{s}" for s in item.get("recommended_next_assessments", [])[:3]],
                ]
                grounding = retrieve_grounded_catalog_context(
                    career_id=str(item["career_id"]),
                    allowed_evidence_ids=allowed_ids,
                )
                alts = [
                    r["career_id"]
                    for r in recommendations
                    if r["career_id"] != item["career_id"]
                ][:2]
                ctx = AIRequestContext(
                    task_type="career_recommendation_explanation",
                    prompt_version="v2",
                    parameters={
                        "career_id": item["career_id"],
                        "career_title": item["title"],
                        "alignment_score": item["alignment_score"],
                        "evidence_coverage": item["evidence_coverage"],
                        "verified_matched": item["verified_matched_skills"],
                        "unassessed": item["unassessed_skills"],
                        "alternative_career_ids": alts,
                        "short_term_goal": (profile or {}).get("short_term_goal", ""),
                        "allowed_evidence_ids": allowed_ids,
                        "grounding_catalog": grounding,
                    },
                )
                step_mode, validated, step_fallback, step_notice = (
                    await self._orchestrator.execute_grounded(
                        user_id=user_id,
                        context=ctx,
                        schema_cls=CareerInsightsAIOutput,
                    )
                )
                if step_fallback:
                    fallback_any = True
                if step_notice and not notice_msg:
                    notice_msg = step_notice
                if validated is not None:
                    valid_cites, _ = validate_cited_evidence_ids(
                        validated.cited_evidence_ids, set(allowed_ids)
                    )
                    validated.cited_evidence_ids = valid_cites
                    validated.alternative_career_ids = validate_alternative_careers(
                        validated.alternative_career_ids, str(item["career_id"])
                    )
                    item["ai_insights"] = validated.model_dump()
                    first_next = (
                        validated.recommended_next_steps[0]
                        if validated.recommended_next_steps
                        else ""
                    )
                    item["ai_personalized_explanation"] = (
                        f"{validated.why_it_matches} Next step: {first_next}".strip()
                    )
                    mode = step_mode
                    enhanced_any = True

            lbl = ai_mode_label(mode)
            if enhanced_any:
                return (
                    "hybrid_llm_enhanced",
                    True,
                    lbl,
                    mode,
                    lbl,
                    fallback_any,
                    notice_msg,
                )
            return (
                "rule_based_deterministic",
                False,
                notice_msg or lbl,
                "rule_based",
                lbl,
                fallback_any,
                notice_msg or "Deterministic rule-based alignment scoring active.",
            )

        if not await self._ai_provider.is_ready():
            return (
                "rule_based_deterministic",
                False,
                "Rule-Based Hybrid Recommendation Engine (no external LLM configured)",
                "rule_based",
                ai_mode_label("rule_based"),
                False,
                None,
            )

        enhanced_any = False
        for item in recommendations[:3]:
            try:
                ctx = AIRequestContext(
                    task_type="career_recommendation_explanation",
                    prompt_version="v1",
                    parameters={
                        "career_title": item["title"],
                        "alignment_score": item["alignment_score"],
                        "evidence_coverage": item["evidence_coverage"],
                        "verified_matched": item["verified_matched_skills"],
                        "unassessed": item["unassessed_skills"],
                        "short_term_goal": (profile or {}).get("short_term_goal", ""),
                    },
                )
                ai_resp = await self._ai_provider.generate_structured(ctx)
                item["ai_personalized_explanation"] = (
                    f"{ai_resp.content.get('why_it_matches', ai_resp.content.get('summary', ''))} "
                    f"Next step: {ai_resp.content.get('next_step', '')}"
                ).strip()
                enhanced_any = True
            except (AIProviderError, NotImplementedError) as exc:
                logger.warning(
                    "Optional AI explanation fallback triggered",
                    extra={"provider": self._ai_provider.provider_name, "error": str(exc)},
                )

        if enhanced_any:
            is_sim = getattr(self._ai_provider, "is_simulated", False)
            lbl = ai_mode_label("simulated_mock" if is_sim else "live_ai")
            mode_k: AIModeKind = "simulated_mock" if is_sim else "live_ai"
            return ("hybrid_llm_enhanced", True, lbl, mode_k, lbl, False, None)
        return (
            "rule_based_deterministic",
            False,
            "Rule-Based Hybrid Recommendation Engine (LLM fallback to deterministic baseline)",
            "rule_based",
            ai_mode_label("rule_based"),
            True,
            "AI fallback to deterministic baseline.",
        )

    async def refresh_recommendations(
        self,
        *,
        client_id: str,
        trigger_source: str = "manual_refresh",
        preloaded_profile: Any | None = None,
    ) -> RecommendationListResponse:
        """Recalculate ranked recommendations, optionally enhance top explanations, and persist."""
        profile_record = (
            preloaded_profile
            if preloaded_profile is not None
            else self._career_repo.get_career_profile(client_id)
        )
        profile_data = profile_record.profile if profile_record else None
        skill_profile = self._get_skill_profile_dict(client_id)
        saved_ids = {row.career_id for row in self._career_repo.list_saved_careers(client_id)}

        ranked = generate_ranked_recommendations(
            profile=profile_data,
            skill_profile=skill_profile,
            saved_career_ids=saved_ids,
        )

        (
            engine_mode,
            ai_active,
            ai_label,
            mode_kind,
            mode_lbl,
            fallback_used,
            ai_limitations,
        ) = await self._maybe_enhance_with_ai(
            user_id=client_id,
            recommendations=ranked,
            profile=profile_data,
        )

        now = datetime.now(UTC).isoformat()
        snapshot_id = str(uuid.uuid4())
        assessments_completed = int(skill_profile.get("assessments_completed", 0))

        payload = {
            "client_id": client_id,
            "snapshot_id": snapshot_id,
            "generated_at": now,
            "trigger_source": trigger_source,
            "profile_configured": profile_record is not None,
            "assessments_completed": assessments_completed,
            "explanation_engine": engine_mode,
            "ai_provider_active": ai_active,
            "ai_provider_label": ai_label,
            "ai_mode": mode_kind,
            "ai_mode_label": mode_lbl,
            "ai_fallback_used": fallback_used,
            "ai_limitations": ai_limitations,
            "recommendations": ranked,
            "disclaimer": RECOMMENDATION_DISCLAIMER,
        }

        top = ranked[0]
        self._career_repo.save_recommendation_snapshot(
            RecommendationSnapshotRecord(
                snapshot_id=snapshot_id,
                client_id=client_id,
                trigger_source=trigger_source,
                top_career_id=str(top["career_id"]),
                top_career_title=str(top["title"]),
                top_score=float(top["alignment_score"]),
                explanation_engine=engine_mode,
                payload=payload,
                created_at=now,
            )
        )
        return RecommendationListResponse(**payload)

    async def get_recommendations(self, *, client_id: str) -> RecommendationListResponse:
        """Return recommendations synchronized with profile, assessments, and saves."""
        pg_url = str(getattr(self._career_repo, "database_url", "") or "")
        tx_scope = postgres_user_tx_scope(pg_url, client_id) if pg_url else nullcontext()
        with tx_scope:
            latest = self._career_repo.get_latest_snapshot(client_id)
            skill_profile = self._get_skill_profile_dict(client_id)
            profile_record = self._career_repo.get_career_profile(client_id)
            saved_ids = {row.career_id for row in self._career_repo.list_saved_careers(client_id)}

        current_assessments = int(skill_profile.get("assessments_completed", 0))
        profile_updated_newer = False
        if latest and profile_record:
            try:
                prof_dt = datetime.fromisoformat(profile_record.updated_at.replace(" ", "T"))
                snap_dt = datetime.fromisoformat(latest.created_at.replace(" ", "T"))
                profile_updated_newer = prof_dt > snap_dt
            except ValueError:
                profile_updated_newer = profile_record.updated_at > latest.created_at
        profile_state_mismatch = bool(
            latest
            and bool(latest.payload.get("profile_configured")) != (profile_record is not None)
        )
        assessments_changed = bool(
            latest and int(latest.payload.get("assessments_completed", -1)) != current_assessments
        )

        if (
            latest is None
            or profile_updated_newer
            or profile_state_mismatch
            or assessments_changed
        ):
            return await self.refresh_recommendations(
                client_id=client_id,
                trigger_source="auto_sync",
            )

        # Keep saved bookmark flags synchronized on cached snapshot
        payload = dict(latest.payload)
        recs = list(payload.get("recommendations", []))
        for item in recs:
            item["is_saved"] = item["career_id"] in saved_ids
        payload["recommendations"] = recs
        return RecommendationListResponse(**payload)

    def get_recommendation_history(self, *, client_id: str) -> RecommendationHistoryResponse:
        """List historical recommendation recalculations."""
        rows = self._career_repo.list_recommendation_history(client_id)
        return RecommendationHistoryResponse(
            client_id=client_id,
            history=[
                RecommendationHistoryEntry(
                    snapshot_id=row.snapshot_id,
                    trigger_source=row.trigger_source,
                    top_career_id=row.top_career_id,
                    top_career_title=row.top_career_title,
                    top_score=row.top_score,
                    explanation_engine=row.explanation_engine,
                    created_at=row.created_at,
                )
                for row in rows
            ],
        )

    def save_career_preference(
        self,
        *,
        client_id: str,
        career_id: str,
        notes: str = "",
    ) -> SavedCareerEntry:
        """Save a preferred career path for a student workspace."""
        entry = CAREERS_BY_ID.get(career_id)
        if entry is None:
            raise AppError(
                message=f"Career '{career_id}' does not exist.",
                code="CAREER_NOT_FOUND",
                status_code=status.HTTP_404_NOT_FOUND,
            )
        record = self._career_repo.save_career(client_id, career_id, notes.strip())
        return SavedCareerEntry(
            career_id=entry.id,
            title=entry.title,
            domain=entry.domain,
            notes=record.notes,
            saved_at=record.saved_at,
        )

    def remove_saved_career(self, *, client_id: str, career_id: str) -> None:
        """Remove a saved career preference."""
        self._career_repo.remove_saved_career(client_id, career_id)

    def list_saved_careers(self, *, client_id: str) -> SavedCareersResponse:
        """Return all saved career preferences for a student workspace."""
        rows = self._career_repo.list_saved_careers(client_id)
        entries: list[SavedCareerEntry] = []
        for row in rows:
            career = CAREERS_BY_ID.get(row.career_id)
            if career is not None:
                entries.append(
                    SavedCareerEntry(
                        career_id=career.id,
                        title=career.title,
                        domain=career.domain,
                        notes=row.notes,
                        saved_at=row.saved_at,
                    )
                )
        return SavedCareersResponse(client_id=client_id, saved_careers=entries)
