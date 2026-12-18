"""Orchestration service for Phase 6 Intelligent Mock Interview."""

import logging
import uuid
from datetime import UTC, datetime
from typing import Any, Literal

from fastapi import status

from app.core.exceptions import AppError
from app.data.career_catalog import CAREERS_BY_ID
from app.data.interview_bank import QUESTIONS_BY_ID
from app.repositories.assessment_repository import AssessmentRepositoryPort
from app.repositories.career_repository import CareerRepositoryPort
from app.repositories.interview_repository import (
    InterviewRepositoryPort,
    InterviewSessionRecord,
)
from app.schemas.interviews import (
    InterviewAnswerEvaluation,
    InterviewHistoryEntry,
    InterviewHistoryResponse,
    InterviewMode,
    InterviewSessionDetail,
)
from app.services.adaptive_engine import aggregate_skill_profile
from app.services.ai_provider import (
    AIModeKind,
    AIOrchestrator,
    AIProviderError,
    AIProviderPort,
    AIRequestContext,
    SemanticInterviewAIOutput,
    UnconfiguredAIProvider,
    ai_mode_label,
    sanitize_prompt_input,
)
from app.services.grounding import (
    retrieve_grounded_catalog_context,
    validate_cited_evidence_ids,
)
from app.services.interview_engine import (
    INTERVIEW_DISCLAIMER,
    evaluate_interview_answer,
    select_interview_questions,
)
from app.services.skill_gap_engine import evaluate_career_skill_gap

logger = logging.getLogger("careertwin.interviews")


class InterviewService:
    """Coordinates personalized mock interview sessions, scoring, persistence, and AI fallback."""

    def __init__(
        self,
        *,
        interview_repo: InterviewRepositoryPort,
        career_repo: CareerRepositoryPort,
        assessment_repo: AssessmentRepositoryPort,
        ai_provider: AIProviderPort | None = None,
        orchestrator: AIOrchestrator | None = None,
    ) -> None:
        self._interview_repo = interview_repo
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

    async def _maybe_enhance_answer_feedback(
        self,
        *,
        user_id: str,
        career_id: str,
        question_id: str,
        career_title: str,
        prompt: str,
        answer_text: str,
        deterministic_eval: dict[str, Any],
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
            allowed_ids = [f"interview:{question_id}", f"career:{career_id}"]
            ctx = AIRequestContext(
                task_type="mock_interview_feedback",
                prompt_version="v2",
                parameters={
                    "career_id": career_id,
                    "career_title": career_title,
                    "question_id": question_id,
                    "question_focus": deterministic_eval["skill_focus"],
                    "question_prompt": sanitize_prompt_input(prompt, max_length=240),
                    "candidate_response": sanitize_prompt_input(answer_text, max_length=700),
                    "missing_concepts": deterministic_eval["missing_concepts"][:4],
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
                schema_cls=SemanticInterviewAIOutput,
            )
            lbl = ai_mode_label(mode)
            if validated is not None:
                valid_cites, _ = validate_cited_evidence_ids(
                    validated.cited_evidence_ids, set(allowed_ids)
                )
                validated.cited_evidence_ids = valid_cites
                semantic_text = (
                    f"{validated.conceptual_understanding} "
                    f"Follow-up: {validated.follow_up_question}"
                ).strip()
                return (
                    "hybrid_llm_enhanced",
                    True,
                    lbl,
                    semantic_text,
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
                "Rule-Based Rubric Interview Evaluator (no external LLM configured)",
                None,
                "rule_based",
                ai_mode_label("rule_based"),
                False,
                None,
                None,
            )

        try:
            ctx = AIRequestContext(
                task_type="mock_interview_feedback",
                prompt_version="v1",
                parameters={
                    "career_title": career_title,
                    "question_focus": deterministic_eval["skill_focus"],
                    "question_prompt": sanitize_prompt_input(prompt, max_length=240),
                    "candidate_response": sanitize_prompt_input(answer_text, max_length=600),
                    "missing_concepts": deterministic_eval["missing_concepts"][:4],
                },
            )
            resp = await self._ai_provider.generate_structured(ctx)
            semantic_text = (
                f"{resp.content.get('conceptual_understanding', resp.content.get('summary', ''))} "
                f"Next: {resp.content.get('follow_up_question', resp.content.get('next_step', ''))}"
            ).strip()
            is_sim = getattr(self._ai_provider, "is_simulated", False)
            mode_k: AIModeKind = "simulated_mock" if is_sim else "live_ai"
            lbl = ai_mode_label(mode_k)
            return ("hybrid_llm_enhanced", True, lbl, semantic_text, mode_k, lbl, False, None, None)
        except (AIProviderError, NotImplementedError) as exc:
            logger.warning(
                "Optional AI mock interview feedback fallback triggered",
                extra={"provider": self._ai_provider.provider_name, "error": str(exc)},
            )
            return (
                "rule_based_deterministic",
                False,
                "Rule-Based Rubric Interview Evaluator (LLM fallback to deterministic baseline)",
                None,
                "rule_based",
                ai_mode_label("rule_based"),
                True,
                None,
                "AI fallback to deterministic rubric evaluation.",
            )

    async def start_session(
        self,
        *,
        client_id: str,
        career_id: str,
        mode: InterviewMode,
    ) -> InterviewSessionDetail:
        """Create and persist a personalized interview session for career_id and mode."""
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
        gap_analysis = evaluate_career_skill_gap(
            career,
            profile=profile_data,
            skill_profile=skill_profile,
        )

        questions = select_interview_questions(
            career=career,
            gap_analysis=gap_analysis,
            mode=mode,
            limit=3,
        )

        if self._orchestrator is not None:
            mode_kind = self._orchestrator.current_mode()
            ai_ready = mode_kind != "rule_based"
            mode_lbl = ai_mode_label(mode_kind)
            engine_mode: Literal["rule_based_deterministic", "hybrid_llm_enhanced"] = (
                "hybrid_llm_enhanced" if ai_ready else "rule_based_deterministic"
            )
            ai_label = mode_lbl
        else:
            ai_ready = await self._ai_provider.is_ready()
            is_sim = getattr(self._ai_provider, "is_simulated", False)
            mode_kind = (
                ("simulated_mock" if is_sim else "live_ai")
                if ai_ready
                else "rule_based"
            )
            mode_lbl = ai_mode_label(mode_kind)
            engine_mode = "hybrid_llm_enhanced" if ai_ready else "rule_based_deterministic"
            ai_label = (
                mode_lbl
                if ai_ready
                else "Rule-Based Rubric Interview Evaluator (no external LLM configured)"
            )

        now = datetime.now(UTC).isoformat()
        session_id = str(uuid.uuid4())
        payload: dict[str, Any] = {
            "session_id": session_id,
            "client_id": client_id,
            "career_id": career.id,
            "career_title": career.title,
            "mode": mode,
            "status": "in_progress",
            "total_questions": len(questions),
            "answered_count": 0,
            "overall_rubric_score": None,
            "evaluation_engine": engine_mode,
            "ai_provider_active": ai_ready,
            "ai_provider_label": ai_label,
            "ai_mode": mode_kind,
            "ai_mode_label": mode_lbl,
            "ai_fallback_used": False,
            "ai_limitations": None,
            "questions": questions,
            "evaluations": [],
            "improvement_recommendations": [],
            "disclaimer": INTERVIEW_DISCLAIMER,
            "created_at": now,
            "completed_at": None,
        }
        self._interview_repo.save_session(
            InterviewSessionRecord(
                session_id=session_id,
                client_id=client_id,
                career_id=career.id,
                career_title=career.title,
                mode=mode,
                status="in_progress",
                payload=payload,
                created_at=now,
                completed_at=None,
            )
        )
        return InterviewSessionDetail(**payload)

    async def submit_answer(
        self,
        *,
        client_id: str,
        session_id: str,
        question_id: str,
        answer_text: str,
    ) -> InterviewSessionDetail:
        """Evaluate submitted text response, prevent duplicates, and persist session state."""
        record = self._interview_repo.get_session(session_id, client_id)
        if record is None:
            raise AppError(
                message="Mock interview session was not found.",
                code="INTERVIEW_SESSION_NOT_FOUND",
                status_code=status.HTTP_404_NOT_FOUND,
            )

        payload = dict(record.payload)
        questions: list[dict[str, Any]] = list(payload.get("questions", []))
        evaluations: list[dict[str, Any]] = list(payload.get("evaluations", []))

        target_q_meta = next(
            (q for q in questions if q.get("question_id") == question_id), None
        )
        if target_q_meta is None:
            raise AppError(
                message=f"Question '{question_id}' does not belong to this session.",
                code="INTERVIEW_QUESTION_NOT_FOUND",
                status_code=status.HTTP_404_NOT_FOUND,
            )

        if any(e.get("question_id") == question_id for e in evaluations):
            raise AppError(
                message=f"Question '{question_id}' was already evaluated in this session.",
                code="DUPLICATE_INTERVIEW_ANSWER",
                status_code=status.HTTP_409_CONFLICT,
            )

        bank_entry = QUESTIONS_BY_ID.get(question_id)
        if bank_entry is None:
            raise AppError(
                message="Interview rubric definition could not be loaded.",
                code="INTERVIEW_BANK_MISSING",
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            )

        clean_answer = sanitize_prompt_input(answer_text, max_length=5000)
        if len(clean_answer.strip()) < 10:
            raise AppError(
                message="Please provide a valid practice answer of at least 10 characters.",
                code="INVALID_INTERVIEW_ANSWER",
                status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            )

        deterministic = evaluate_interview_answer(
            question=bank_entry,
            answer_text=clean_answer,
        )
        (
            engine_mode,
            ai_active,
            ai_label,
            semantic_fb,
            mode_kind,
            mode_lbl,
            fallback_used,
            semantic_struct,
            ai_limitations,
        ) = await self._maybe_enhance_answer_feedback(
            user_id=client_id,
            career_id=str(payload["career_id"]),
            question_id=question_id,
            career_title=str(payload["career_title"]),
            prompt=bank_entry.prompt,
            answer_text=clean_answer,
            deterministic_eval=deterministic,
        )
        eval_item = InterviewAnswerEvaluation(
            **deterministic,
            ai_semantic_feedback=semantic_fb,
            semantic_feedback=semantic_struct,
            ai_mode=mode_kind,
            ai_mode_label=mode_lbl,
            ai_fallback_used=fallback_used,
            evaluation_engine=engine_mode,
        ).model_dump()

        evaluations.append(eval_item)
        target_q_meta["answered"] = True

        answered_count = len(evaluations)
        total_questions = len(questions)
        avg_score = round(
            sum(float(e["rubric_score"]) for e in evaluations) / answered_count,
            1,
        )
        all_improvements: list[str] = []
        for ev in evaluations:
            for tip in ev.get("suggested_improvements", []):
                if tip not in all_improvements:
                    all_improvements.append(str(tip))

        is_complete = answered_count >= total_questions
        completed_at = datetime.now(UTC).isoformat() if is_complete else None
        new_status = "completed" if is_complete else "in_progress"

        payload["questions"] = questions
        payload["evaluations"] = evaluations
        payload["answered_count"] = answered_count
        payload["overall_rubric_score"] = avg_score
        payload["evaluation_engine"] = engine_mode
        payload["ai_provider_active"] = ai_active
        payload["ai_provider_label"] = ai_label
        payload["ai_mode"] = mode_kind
        payload["ai_mode_label"] = mode_lbl
        payload["ai_fallback_used"] = fallback_used
        payload["ai_limitations"] = ai_limitations
        payload["improvement_recommendations"] = all_improvements[:5]
        payload["status"] = new_status
        payload["completed_at"] = completed_at

        self._interview_repo.save_session(
            InterviewSessionRecord(
                session_id=session_id,
                client_id=client_id,
                career_id=record.career_id,
                career_title=record.career_title,
                mode=record.mode,
                status=new_status,
                payload=payload,
                created_at=record.created_at,
                completed_at=completed_at,
            )
        )
        return InterviewSessionDetail(**payload)

    def get_session(self, *, client_id: str, session_id: str) -> InterviewSessionDetail:
        """Retrieve a persisted mock interview session owned by client_id."""
        record = self._interview_repo.get_session(session_id, client_id)
        if record is None:
            raise AppError(
                message="Mock interview session was not found.",
                code="INTERVIEW_SESSION_NOT_FOUND",
                status_code=status.HTTP_404_NOT_FOUND,
            )
        return InterviewSessionDetail(**record.payload)

    def get_history(self, *, client_id: str) -> InterviewHistoryResponse:
        """List chronological mock interview sessions for client_id."""
        rows = self._interview_repo.list_history(client_id)
        entries: list[InterviewHistoryEntry] = []
        for row in rows:
            recs = row.payload.get("improvement_recommendations", [])
            top_tip = (
                str(recs[0])
                if recs
                else "Complete remaining questions to generate targeted improvements."
            )
            entries.append(
                InterviewHistoryEntry(
                    session_id=row.session_id,
                    career_id=row.career_id,
                    career_title=row.career_title,
                    mode=row.mode,  # type: ignore[arg-type]
                    status=row.status,  # type: ignore[arg-type]
                    answered_count=int(row.payload.get("answered_count", 0)),
                    total_questions=int(row.payload.get("total_questions", 0)),
                    overall_rubric_score=row.payload.get("overall_rubric_score"),
                    top_improvement=top_tip,
                    evaluation_engine=str(
                        row.payload.get("evaluation_engine", "rule_based_deterministic")
                    ),
                    created_at=row.created_at,
                    completed_at=row.completed_at,
                )
            )
        return InterviewHistoryResponse(client_id=client_id, history=entries)
