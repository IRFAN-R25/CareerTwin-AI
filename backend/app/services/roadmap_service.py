"""Business orchestration for Phase 5 Adaptive Learning Roadmaps."""

import hashlib
import logging
import uuid
from datetime import UTC, datetime
from typing import Any, Literal

from fastapi import status

from app.core.exceptions import AppError
from app.data.career_catalog import CAREERS_BY_ID
from app.repositories.assessment_repository import AssessmentRepositoryPort
from app.repositories.career_repository import CareerRepositoryPort
from app.repositories.roadmap_repository import (
    PersistedRoadmapRecord,
    RoadmapHistoryRecord,
    RoadmapRepositoryPort,
)
from app.schemas.roadmaps import (
    LearningRoadmapResponse,
    RoadmapHistoryResponse,
    RoadmapUpdateHistoryEntry,
)
from app.services.adaptive_engine import aggregate_skill_profile
from app.services.ai_provider import (
    AIModeKind,
    AIOrchestrator,
    AIProviderError,
    AIProviderPort,
    AIRequestContext,
    RoadmapAIOutput,
    UnconfiguredAIProvider,
    ai_mode_label,
)
from app.services.grounding import (
    retrieve_grounded_catalog_context,
    validate_ai_roadmap_suggestions,
)
from app.services.roadmap_engine import (
    generate_adaptive_roadmap,
    pack_tasks_into_schedule,
    reconcile_adaptation_metadata,
)
from app.services.skill_gap_engine import evaluate_career_skill_gap

logger = logging.getLogger("careertwin.roadmaps")

DEFAULT_DAILY_MINUTES = 60


class RoadmapService:
    """Coordinates adaptive roadmap generation, task progress, adaptation, and AI summaries."""

    def __init__(
        self,
        *,
        roadmap_repo: RoadmapRepositoryPort,
        career_repo: CareerRepositoryPort,
        assessment_repo: AssessmentRepositoryPort,
        ai_provider: AIProviderPort | None = None,
        orchestrator: AIOrchestrator | None = None,
    ) -> None:
        self._roadmap_repo = roadmap_repo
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

    async def _maybe_enhance_roadmap_summary(
        self,
        *,
        user_id: str,
        roadmap_payload: dict[str, Any],
        gap_analysis: dict[str, Any],
        daily_learning_minutes: int,
        completed_tasks: dict[str, dict[str, Any]],
    ) -> tuple[
        Literal["rule_based_deterministic", "hybrid_llm_enhanced"],
        bool,
        str,
        str | None,
        AIModeKind,
        str,
        bool,
        str | None,
    ]:
        if self._orchestrator is not None:
            priorities = gap_analysis.get("learning_priorities", [])
            top_gap_skill = priorities[0]["skill"] if priorities else ""
            allowed_ids = [
                f"career:{roadmap_payload['career_id']}",
                *[f"skill:{p['skill']}" for p in priorities[:4]],
            ]
            ctx = AIRequestContext(
                task_type="learning_roadmap_explanation",
                prompt_version="v2",
                parameters={
                    "career_id": roadmap_payload["career_id"],
                    "career_title": roadmap_payload["career_title"],
                    "total_tasks": roadmap_payload["total_tasks"],
                    "completed_tasks": roadmap_payload["completed_tasks"],
                    "daily_learning_minutes": daily_learning_minutes,
                    "adaptation_summary": roadmap_payload["adaptation_summary"],
                    "top_gap_skill": top_gap_skill,
                    "allowed_evidence_ids": allowed_ids,
                    "grounding_catalog": retrieve_grounded_catalog_context(
                        career_id=str(roadmap_payload["career_id"]),
                        allowed_evidence_ids=allowed_ids,
                    ),
                },
            )
            mode, validated, fallback_used, notice = await self._orchestrator.execute_grounded(
                user_id=user_id,
                context=ctx,
                schema_cls=RoadmapAIOutput,
            )
            lbl = ai_mode_label(mode)
            if validated is not None:
                existing_titles = {
                    str(t.get("title", "")).strip()
                    for w in roadmap_payload.get("weeks", [])
                    for t in w.get("tasks", [])
                }
                accepted = validate_ai_roadmap_suggestions(
                    suggestions=validated.suggested_tasks,
                    career_id=str(roadmap_payload["career_id"]),
                    existing_titles=existing_titles,
                    daily_learning_minutes=daily_learning_minutes,
                )
                weeks = roadmap_payload.get("weeks", [])
                if accepted and weeks:
                    existing_tasks = [t for w in weeks for t in w.get("tasks", [])]
                    for sug in accepted:
                        key = f"ai|{roadmap_payload['career_id']}|{sug['skill']}|{sug['title']}"
                        digest = hashlib.sha256(key.encode("utf-8")).hexdigest()[:10]
                        task_id = f"task_ai_{digest}"
                        prev_done = completed_tasks.get(task_id)
                        est_mins = min(
                            max(15, int(daily_learning_minutes)),
                            max(15, int(sug["estimated_minutes"])),
                        )
                        existing_tasks.append(
                            {
                                "task_id": task_id,
                                "week_number": 1,
                                "day_number": 1,
                                "title": sug["title"],
                                "skill": sug["skill"],
                                "task_type": sug["task_type"],
                                "estimated_minutes": est_mins,
                                "priority": "medium",
                                "learning_objectives": [sug["completion_criterion"]],
                                "practical_exercise": sug["completion_criterion"],
                                "resource_guidance": [
                                    "Complete the drill using official docs and workspace tests."
                                ],
                                "reassessment_category": None,
                                "completed": bool(prev_done),
                                "completed_at": (
                                    prev_done.get("completed_at") if prev_done else None
                                ),
                                "preserved_from_previous": bool(prev_done),
                                "adaptation_note": f"Added via {lbl}.",
                                "completion_criterion": sug["completion_criterion"],
                                "ai_generated": True,
                            }
                        )

                    # Re-pack ALL tasks (deterministic + AI) strictly within daily budget
                    repacked_weeks = pack_tasks_into_schedule(
                        existing_tasks, daily_learning_minutes
                    )
                    roadmap_payload["weeks"] = repacked_weeks
                    all_tasks = [t for w in repacked_weeks for t in w.get("tasks", [])]
                    total_tasks = len(all_tasks)
                    done_count = sum(1 for t in all_tasks if t.get("completed"))
                    roadmap_payload["total_tasks"] = total_tasks
                    roadmap_payload["completed_tasks"] = done_count
                    roadmap_payload["completion_percentage"] = (
                        round((done_count / total_tasks) * 100.0, 1) if total_tasks else 0.0
                    )
                    roadmap_payload["estimated_total_minutes"] = sum(
                        int(t.get("estimated_minutes", 0)) for t in all_tasks
                    )
                    roadmap_payload["estimated_remaining_minutes"] = sum(
                        int(t.get("estimated_minutes", 0))
                        for t in all_tasks
                        if not t.get("completed")
                    )

                summary = f"{validated.summary} Next step: {validated.next_step}".strip()
                return (
                    "hybrid_llm_enhanced",
                    True,
                    lbl,
                    summary,
                    mode,
                    lbl,
                    fallback_used,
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
                notice,
            )

        if not await self._ai_provider.is_ready():
            return (
                "rule_based_deterministic",
                False,
                "Rule-Based Adaptive Roadmap Engine (no external LLM configured)",
                None,
                "rule_based",
                ai_mode_label("rule_based"),
                False,
                None,
            )

        try:
            ctx = AIRequestContext(
                task_type="learning_roadmap_explanation",
                prompt_version="v1",
                parameters={
                    "career_title": roadmap_payload["career_title"],
                    "total_tasks": roadmap_payload["total_tasks"],
                    "completed_tasks": roadmap_payload["completed_tasks"],
                    "daily_learning_minutes": roadmap_payload["daily_learning_minutes"],
                    "adaptation_summary": roadmap_payload["adaptation_summary"],
                },
            )
            resp = await self._ai_provider.generate_structured(ctx)
            summary = (
                f"{resp.content.get('summary', '')} "
                f"Next step: {resp.content.get('next_step', '')}"
            ).strip()
            is_sim = getattr(self._ai_provider, "is_simulated", False)
            mode_k: AIModeKind = "simulated_mock" if is_sim else "live_ai"
            lbl = ai_mode_label(mode_k)
            return ("hybrid_llm_enhanced", True, lbl, summary, mode_k, lbl, False, None)
        except (AIProviderError, NotImplementedError) as exc:
            logger.warning(
                "Optional AI roadmap summary fallback triggered",
                extra={"provider": self._ai_provider.provider_name, "error": str(exc)},
            )
            return (
                "rule_based_deterministic",
                False,
                "Rule-Based Adaptive Roadmap Engine (LLM fallback to deterministic baseline)",
                None,
                "rule_based",
                ai_mode_label("rule_based"),
                True,
                "AI fallback to deterministic baseline.",
            )

    def _build_response(
        self,
        *,
        client_id: str,
        record_payload: dict[str, Any],
    ) -> LearningRoadmapResponse:
        history_rows = self._roadmap_repo.list_history(client_id)
        history = [
            RoadmapUpdateHistoryEntry(
                version_number=row.version_number,
                career_id=row.career_id,
                career_title=row.career_title,
                trigger_source=row.trigger_source,
                change_summary=row.change_summary,
                reasons=row.reasons,
                created_at=row.created_at,
            )
            for row in history_rows
        ]
        clean_payload = {k: v for k, v in record_payload.items() if not k.startswith("_")}
        clean_payload["history"] = history
        return LearningRoadmapResponse(**clean_payload)

    async def generate_roadmap(
        self,
        *,
        client_id: str,
        career_id: str,
        trigger_source: str = "manual_generate",
    ) -> LearningRoadmapResponse:
        """Generate or adapt a personalized roadmap for career_id using live gaps & progress."""
        career = CAREERS_BY_ID.get(career_id)
        if career is None:
            raise AppError(
                message=f"Career '{career_id}' was not found.",
                code="CAREER_NOT_FOUND",
                status_code=status.HTTP_404_NOT_FOUND,
            )

        profile_record = self._career_repo.get_career_profile(client_id)
        profile_data = profile_record.profile if profile_record else None
        daily_minutes = (
            int(profile_data.get("daily_learning_minutes", DEFAULT_DAILY_MINUTES))
            if profile_data
            else DEFAULT_DAILY_MINUTES
        )
        skill_profile = self._get_skill_profile_dict(client_id)
        assessments_completed = int(skill_profile.get("assessments_completed", 0))

        gap_analysis = evaluate_career_skill_gap(
            career,
            profile=profile_data,
            skill_profile=skill_profile,
        )

        previous_record = self._roadmap_repo.get_active_roadmap(client_id)
        previous_payload = previous_record.payload if previous_record else None
        completed_tasks = self._roadmap_repo.get_completed_tasks(client_id, career_id)

        generated = generate_adaptive_roadmap(
            career=career,
            gap_analysis=gap_analysis,
            daily_learning_minutes=daily_minutes,
            completed_task_records=completed_tasks,
            previous_roadmap=previous_payload,
            trigger_source=trigger_source,
        )

        (
            engine_mode,
            ai_active,
            ai_label,
            ai_summary,
            mode_kind,
            mode_lbl,
            fallback_used,
            ai_limitations,
        ) = await self._maybe_enhance_roadmap_summary(
            user_id=client_id,
            roadmap_payload=generated,
            gap_analysis=gap_analysis,
            daily_learning_minutes=daily_minutes,
            completed_tasks=completed_tasks,
        )

        # Reconcile adaptation summary & exact diff counts AFTER AI task insertion
        final_tasks = [t for w in generated.get("weeks", []) for t in w.get("tasks", [])]
        reconciled_summary, diff_meta = reconcile_adaptation_metadata(
            previous_roadmap=previous_payload,
            all_tasks=final_tasks,
            career_id=career.id,
            career_title=career.title,
            trigger_source=trigger_source,
            daily_learning_minutes=daily_minutes,
            weeks_count=len(generated.get("weeks", [])),
        )
        generated["adaptation_summary"] = reconciled_summary
        removed_titles: list[str] = list(diff_meta.get("removed_task_titles", []))
        if removed_titles:
            preview = ", ".join(removed_titles[:4])
            generated["adaptation_reasons"] = [
                *list(generated.get("adaptation_reasons", [])),
                f"Removed task(s): {preview}.",
            ]

        now = datetime.now(UTC).isoformat()
        next_version = (previous_record.version_number + 1) if previous_record else 1
        roadmap_id = (
            previous_record.roadmap_id if previous_record else str(uuid.uuid4())
        )

        persisted_payload: dict[str, Any] = {
            "client_id": client_id,
            "roadmap_id": roadmap_id,
            "version_number": next_version,
            "explanation_engine": engine_mode,
            "ai_provider_active": ai_active,
            "ai_provider_label": ai_label,
            "ai_mode": mode_kind,
            "ai_mode_label": mode_lbl,
            "ai_fallback_used": fallback_used,
            "ai_personalized_summary": ai_summary,
            "ai_limitations": ai_limitations,
            "_assessments_completed": assessments_completed,
            "_profile_updated_at": profile_record.updated_at if profile_record else None,
            "_removed_task_titles": removed_titles,
            "_adaptation_diff": diff_meta,
            **generated,
        }

        self._roadmap_repo.save_active_roadmap(
            PersistedRoadmapRecord(
                client_id=client_id,
                roadmap_id=roadmap_id,
                career_id=career.id,
                version_number=next_version,
                payload=persisted_payload,
                updated_at=now,
            )
        )
        self._roadmap_repo.add_history_entry(
            client_id,
            RoadmapHistoryRecord(
                version_number=next_version,
                career_id=career.id,
                career_title=career.title,
                trigger_source=trigger_source,
                change_summary=generated["adaptation_summary"],
                reasons=list(generated["adaptation_reasons"]),
                created_at=now,
            ),
        )
        return self._build_response(client_id=client_id, record_payload=persisted_payload)

    async def get_current_roadmap(
        self,
        *,
        client_id: str,
    ) -> LearningRoadmapResponse | None:
        """Return active roadmap, auto-adapting if profile or assessments changed."""
        active = self._roadmap_repo.get_active_roadmap(client_id)
        if active is None:
            return None

        profile_record = self._career_repo.get_career_profile(client_id)
        skill_profile = self._get_skill_profile_dict(client_id)
        latest_assessments = self._assessment_repo.list_client_results(client_id)
        latest_assessment_time = (
            latest_assessments[0].created_at if latest_assessments else None
        )

        stored_profile_ts = active.payload.get("_profile_updated_at")
        profile_changed = bool(
            profile_record and profile_record.updated_at != stored_profile_ts
        )
        assessment_newer = bool(
            latest_assessment_time and latest_assessment_time > active.updated_at
        )
        count_changed = int(active.payload.get("_assessments_completed", -1)) != int(
            skill_profile.get("assessments_completed", 0)
        )

        if assessment_newer or count_changed:
            return await self.generate_roadmap(
                client_id=client_id,
                career_id=active.career_id,
                trigger_source="assessment_updated",
            )
        if profile_changed:
            return await self.generate_roadmap(
                client_id=client_id,
                career_id=active.career_id,
                trigger_source="profile_updated",
            )

        return self._build_response(client_id=client_id, record_payload=active.payload)

    async def adapt_existing_roadmap_if_present(
        self,
        *,
        client_id: str,
        trigger_source: str,
    ) -> LearningRoadmapResponse | None:
        """Automatically adapt an existing active roadmap when upstream evidence changes."""
        active = self._roadmap_repo.get_active_roadmap(client_id)
        if active is None:
            return None
        return await self.generate_roadmap(
            client_id=client_id,
            career_id=active.career_id,
            trigger_source=trigger_source,
        )

    def toggle_task(
        self,
        *,
        client_id: str,
        task_id: str,
        completed: bool,
        career_id: str | None = None,
    ) -> LearningRoadmapResponse:
        """Toggle task completion state on server, preserving history and recalculating metrics."""
        active = self._roadmap_repo.get_active_roadmap(client_id)
        if active is None:
            raise AppError(
                message="No active learning roadmap found for this workspace.",
                code="ROADMAP_NOT_FOUND",
                status_code=status.HTTP_404_NOT_FOUND,
            )

        if career_id and career_id != active.career_id:
            raise AppError(
                message="Requested career does not match the active roadmap.",
                code="ROADMAP_CAREER_MISMATCH",
                status_code=status.HTTP_409_CONFLICT,
            )

        payload = dict(active.payload)
        target_task: dict[str, Any] | None = None
        for week in payload.get("weeks", []):
            for task in week.get("tasks", []):
                if task.get("task_id") == task_id:
                    target_task = task
                    break
            if target_task is not None:
                break

        if target_task is None:
            raise AppError(
                message=f"Roadmap task '{task_id}' was not found.",
                code="ROADMAP_TASK_NOT_FOUND",
                status_code=status.HTTP_404_NOT_FOUND,
            )

        completed_at = self._roadmap_repo.set_task_completion(
            client_id=client_id,
            career_id=active.career_id,
            task_id=task_id,
            completed=completed,
            task_snapshot=dict(target_task),
        )
        target_task["completed"] = completed
        target_task["completed_at"] = completed_at

        all_tasks = [
            task for week in payload.get("weeks", []) for task in week.get("tasks", [])
        ]
        total_tasks = len(all_tasks)
        completed_count = sum(1 for t in all_tasks if t.get("completed"))
        payload["total_tasks"] = total_tasks
        payload["completed_tasks"] = completed_count
        payload["completion_percentage"] = (
            round((completed_count / total_tasks) * 100.0, 1) if total_tasks > 0 else 0.0
        )
        payload["estimated_remaining_minutes"] = sum(
            int(t.get("estimated_minutes", 0))
            for t in all_tasks
            if not t.get("completed")
        )

        now = datetime.now(UTC).isoformat()
        self._roadmap_repo.save_active_roadmap(
            PersistedRoadmapRecord(
                client_id=client_id,
                roadmap_id=active.roadmap_id,
                career_id=active.career_id,
                version_number=active.version_number,
                payload=payload,
                updated_at=now,
            )
        )
        return self._build_response(client_id=client_id, record_payload=payload)

    def get_history(self, *, client_id: str) -> RoadmapHistoryResponse:
        """Return roadmap adaptation history newest first."""
        rows = self._roadmap_repo.list_history(client_id)
        return RoadmapHistoryResponse(
            client_id=client_id,
            history=[
                RoadmapUpdateHistoryEntry(
                    version_number=row.version_number,
                    career_id=row.career_id,
                    career_title=row.career_title,
                    trigger_source=row.trigger_source,
                    change_summary=row.change_summary,
                    reasons=row.reasons,
                    created_at=row.created_at,
                )
                for row in rows
            ],
        )
