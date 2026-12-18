"""Authoritative backend orchestration for adaptive skill assessments."""

import hashlib
import hmac
import secrets
import uuid
from datetime import UTC, datetime
from typing import Any

from fastapi import status

from app.core.exceptions import AppError
from app.data.question_bank import (
    ALL_QUESTIONS,
    ASSESSMENT_CATALOG,
    ASSESSMENTS_BY_ID,
    CATEGORY_DEFINITIONS,
    QUESTIONS_BY_ID,
    get_questions_for_assessment,
)
from app.data.question_models import QuestionItem
from app.repositories.assessment_repository import (
    AssessmentRepositoryPort,
    AssessmentSessionRecord,
    CompletedResultSummary,
    DuplicateAnswerConflictError,
)
from app.schemas.assessments import (
    ActiveQuestionPayload,
    AssessmentCatalogResponse,
    AssessmentHistoryEntry,
    AssessmentHistoryResponse,
    AssessmentResultResponse,
    AssessmentSummary,
    NextQuestionResponse,
    StartAssessmentRequest,
    StartAssessmentResponse,
    StudentSkillProfileResponse,
    SubmitAnswerRequest,
    SubmitAnswerResponse,
)
from app.services.adaptive_engine import (
    RecordedAnswerRecord,
    aggregate_skill_profile,
    evaluate_assessment_session,
    select_next_question,
    step_difficulty,
)


def _hash_session_token(token: str) -> str:
    return hashlib.sha256(token.encode("utf-8")).hexdigest()


def _to_active_question(
    question: QuestionItem,
    *,
    question_number: int,
    total_questions: int,
) -> ActiveQuestionPayload:
    """Serialize a question for an active session WITHOUT correct_index or explanation."""
    return ActiveQuestionPayload(
        question_id=question.id,
        category=question.category,
        category_label=CATEGORY_DEFINITIONS[question.category].label,
        difficulty=question.difficulty,
        prompt=question.prompt,
        options=list(question.options),
        skill_tags=list(question.skill_tags),
        question_number=question_number,
        total_questions=total_questions,
    )


class AssessmentService:
    """Coordinates adaptive question delivery, scoring, and local persistence."""

    def __init__(self, repository: AssessmentRepositoryPort) -> None:
        self._repo = repository

    def list_assessments(self) -> AssessmentCatalogResponse:
        """Return available assessments without exposing questions or answer keys."""
        summaries: list[AssessmentSummary] = []
        for defn in ASSESSMENT_CATALOG:
            pool_count = len(get_questions_for_assessment(defn.id))
            category_group = (
                "Multi-Domain"
                if defn.category == "comprehensive"
                else CATEGORY_DEFINITIONS[defn.category].group
            )
            summaries.append(
                AssessmentSummary(
                    id=defn.id,
                    title=defn.title,
                    category=defn.category,
                    category_group=category_group,
                    description=defn.description,
                    question_count=defn.question_count,
                    estimated_minutes=defn.estimated_minutes,
                    available_question_pool=pool_count,
                    instructions=list(defn.instructions),
                )
            )
        return AssessmentCatalogResponse(
            assessments=summaries,
            total_curated_questions=len(ALL_QUESTIONS),
        )

    def start_session(
        self,
        *,
        client_id: str,
        payload: StartAssessmentRequest,
    ) -> StartAssessmentResponse:
        """Create an isolated assessment session and deliver the calibrated first question."""
        assessment = ASSESSMENTS_BY_ID.get(payload.assessment_id)
        if assessment is None:
            raise AppError(
                message=f"Assessment '{payload.assessment_id}' does not exist.",
                code="ASSESSMENT_NOT_FOUND",
                status_code=status.HTTP_404_NOT_FOUND,
            )

        first_question = select_next_question(
            assessment_id=assessment.id,
            target_difficulty=payload.starting_level,
            asked_question_ids=[],
        )
        if first_question is None:
            raise AppError(
                message="No curated questions available for this assessment.",
                code="QUESTION_BANK_EMPTY",
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            )

        session_id = str(uuid.uuid4())
        session_token = secrets.token_urlsafe(32)
        now = datetime.now(UTC).isoformat()

        record = AssessmentSessionRecord(
            id=session_id,
            client_id=client_id,
            session_token_hash=_hash_session_token(session_token),
            assessment_id=assessment.id,
            starting_level=payload.starting_level,
            status="active",
            current_difficulty=payload.starting_level,
            consecutive_correct=0,
            consecutive_struggle=0,
            total_questions=assessment.question_count,
            delivered_question_ids=[first_question.id],
            difficulty_history=[],
            started_at=now,
            completed_at=None,
        )
        self._repo.create_session(record)

        return StartAssessmentResponse(
            session_id=session_id,
            session_token=session_token,
            assessment_id=assessment.id,
            assessment_title=assessment.title,
            starting_level=payload.starting_level,
            current_difficulty=payload.starting_level,
            total_questions=assessment.question_count,
            instructions=list(assessment.instructions),
            first_question=_to_active_question(
                first_question,
                question_number=1,
                total_questions=assessment.question_count,
            ),
        )

    def _authorize_session(
        self,
        *,
        session_id: str,
        session_token: str | None,
        client_id: str | None = None,
    ) -> AssessmentSessionRecord:
        session = self._repo.get_session(session_id)
        if session is None:
            raise AppError(
                message="Assessment session was not found.",
                code="SESSION_NOT_FOUND",
                status_code=status.HTTP_404_NOT_FOUND,
            )

        token_valid = bool(
            session_token
            and hmac.compare_digest(
                _hash_session_token(session_token.strip()),
                session.session_token_hash,
            )
        )
        if not token_valid:
            raise AppError(
                message="Valid X-Session-Token is required to access this assessment session.",
                code="SESSION_FORBIDDEN",
                status_code=status.HTTP_403_FORBIDDEN,
            )

        if client_id is not None and not hmac.compare_digest(client_id, session.client_id):
            raise AppError(
                message="This assessment session belongs to a different client workspace.",
                code="SESSION_CLIENT_MISMATCH",
                status_code=status.HTTP_403_FORBIDDEN,
            )

        return session

    def get_next_question(
        self,
        *,
        session_id: str,
        session_token: str | None,
        client_id: str,
    ) -> NextQuestionResponse:
        """Return the current pending or next adaptive question without leaking answers."""
        session = self._authorize_session(
            session_id=session_id,
            session_token=session_token,
            client_id=client_id,
        )
        answers = self._repo.list_answers(session_id)

        if session.status == "completed":
            return NextQuestionResponse(
                session_id=session.id,
                status="completed",
                current_difficulty=session.current_difficulty,
                answered_count=len(answers),
                total_questions=session.total_questions,
                question=None,
            )

        # If a question was already delivered and awaits submission, return it idempotently
        if len(session.delivered_question_ids) > len(answers):
            active_qid = session.delivered_question_ids[-1]
            active_q = QUESTIONS_BY_ID[active_qid]
            return NextQuestionResponse(
                session_id=session.id,
                status="active",
                current_difficulty=session.current_difficulty,
                answered_count=len(answers),
                total_questions=session.total_questions,
                question=_to_active_question(
                    active_q,
                    question_number=len(answers) + 1,
                    total_questions=session.total_questions,
                ),
            )

        if len(answers) >= session.total_questions:
            return NextQuestionResponse(
                session_id=session.id,
                status="active",
                current_difficulty=session.current_difficulty,
                answered_count=len(answers),
                total_questions=session.total_questions,
                question=None,
            )

        next_q = select_next_question(
            assessment_id=session.assessment_id,
            target_difficulty=session.current_difficulty,
            asked_question_ids=session.delivered_question_ids,
        )
        if next_q is None:
            return NextQuestionResponse(
                session_id=session.id,
                status="active",
                current_difficulty=session.current_difficulty,
                answered_count=len(answers),
                total_questions=session.total_questions,
                question=None,
            )

        updated_delivered = [*session.delivered_question_ids, next_q.id]
        self._repo.update_session_progress(
            session_id=session.id,
            current_difficulty=session.current_difficulty,
            consecutive_correct=session.consecutive_correct,
            consecutive_struggle=session.consecutive_struggle,
            delivered_question_ids=updated_delivered,
            difficulty_history=session.difficulty_history,
        )

        return NextQuestionResponse(
            session_id=session.id,
            status="active",
            current_difficulty=session.current_difficulty,
            answered_count=len(answers),
            total_questions=session.total_questions,
            question=_to_active_question(
                next_q,
                question_number=len(answers) + 1,
                total_questions=session.total_questions,
            ),
        )

    def submit_answer(
        self,
        *,
        session_id: str,
        session_token: str | None,
        client_id: str,
        payload: SubmitAnswerRequest,
    ) -> SubmitAnswerResponse:
        """Authoritatively evaluate one answer, prevent duplicates, and adapt difficulty."""
        session = self._authorize_session(
            session_id=session_id,
            session_token=session_token,
            client_id=client_id,
        )
        if session.status == "completed":
            raise AppError(
                message="Cannot submit answers to a completed assessment session.",
                code="SESSION_ALREADY_COMPLETED",
                status_code=status.HTTP_409_CONFLICT,
            )

        answers = self._repo.list_answers(session_id)
        answered_ids = {a.question_id for a in answers}
        if payload.question_id in answered_ids:
            raise AppError(
                message=f"An answer for question '{payload.question_id}' was already submitted.",
                code="DUPLICATE_ANSWER",
                status_code=status.HTTP_409_CONFLICT,
            )

        if (
            not session.delivered_question_ids
            or session.delivered_question_ids[-1] != payload.question_id
        ):
            raise AppError(
                message="Question is not the currently active question for this session.",
                code="INVALID_QUESTION_FOR_SESSION",
                status_code=status.HTTP_400_BAD_REQUEST,
            )

        question = QUESTIONS_BY_ID.get(payload.question_id)
        if question is None:
            raise AppError(
                message="Question record could not be resolved.",
                code="QUESTION_NOT_FOUND",
                status_code=status.HTTP_404_NOT_FOUND,
            )

        is_correct = (not payload.skipped) and (payload.selected_index == question.correct_index)
        question_order = len(answers) + 1
        answer_record = RecordedAnswerRecord(
            question_id=question.id,
            category=question.category,
            difficulty=question.difficulty,
            selected_index=payload.selected_index,
            skipped=payload.skipped,
            is_correct=is_correct,
            question_order=question_order,
        )

        try:
            self._repo.record_answer(session.id, answer_record)
        except DuplicateAnswerConflictError as exc:
            raise AppError(
                message=str(exc),
                code="DUPLICATE_ANSWER",
                status_code=status.HTTP_409_CONFLICT,
            ) from exc

        transition = step_difficulty(
            current_difficulty=session.current_difficulty,
            consecutive_correct=session.consecutive_correct,
            consecutive_struggle=session.consecutive_struggle,
            is_correct=is_correct,
            skipped=payload.skipped,
        )

        outcome: str = "skipped" if payload.skipped else ("correct" if is_correct else "incorrect")
        updated_history = [
            *session.difficulty_history,
            {
                "step": question_order,
                "question_id": question.id,
                "category": CATEGORY_DEFINITIONS[question.category].label,
                "difficulty": question.difficulty,
                "outcome": outcome,
                "next_difficulty": transition.next_difficulty,
                "reason": transition.reason,
            },
        ]

        new_answered_count = question_order
        next_question_payload: ActiveQuestionPayload | None = None
        updated_delivered = list(session.delivered_question_ids)

        if new_answered_count < session.total_questions:
            next_q = select_next_question(
                assessment_id=session.assessment_id,
                target_difficulty=transition.next_difficulty,
                asked_question_ids=updated_delivered,
            )
            if next_q is not None:
                updated_delivered.append(next_q.id)
                next_question_payload = _to_active_question(
                    next_q,
                    question_number=new_answered_count + 1,
                    total_questions=session.total_questions,
                )

        self._repo.update_session_progress(
            session_id=session.id,
            current_difficulty=transition.next_difficulty,
            consecutive_correct=transition.consecutive_correct,
            consecutive_struggle=transition.consecutive_struggle,
            delivered_question_ids=updated_delivered,
            difficulty_history=updated_history,
        )

        return SubmitAnswerResponse(
            session_id=session.id,
            question_id=question.id,
            accepted=True,
            skipped=payload.skipped,
            previous_difficulty=transition.previous_difficulty,
            next_difficulty=transition.next_difficulty,
            difficulty_changed=transition.difficulty_changed,
            adjustment_reason=transition.reason,
            answered_count=new_answered_count,
            total_questions=session.total_questions,
            ready_to_complete=next_question_payload is None,
            next_question=next_question_payload,
        )

    def complete_session(
        self,
        *,
        session_id: str,
        session_token: str | None,
        client_id: str,
    ) -> AssessmentResultResponse:
        """Complete an assessment (full or early), persist results, and update skill profile."""
        session = self._authorize_session(
            session_id=session_id,
            session_token=session_token,
            client_id=client_id,
        )

        if session.status == "completed":
            existing = self._repo.get_result(session.id)
            if existing is not None:
                return AssessmentResultResponse(**existing.summary)

        answers = self._repo.list_answers(session.id)
        evaluated = evaluate_assessment_session(
            assessment_id=session.assessment_id,
            starting_level=session.starting_level,
            total_planned_questions=session.total_questions,
            answers=answers,
            difficulty_history=session.difficulty_history,
        )

        completed_at = datetime.now(UTC).isoformat()
        full_summary: dict[str, Any] = {
            "session_id": session.id,
            "completed_at": completed_at,
            **evaluated,
        }

        result_row = CompletedResultSummary(
            session_id=session.id,
            client_id=session.client_id,
            assessment_id=session.assessment_id,
            overall_score=float(evaluated["overall_score"]),  # type: ignore[arg-type]
            raw_accuracy=float(evaluated["raw_accuracy"]),  # type: ignore[arg-type]
            demonstrated_level=str(evaluated["demonstrated_level"]),
            evidence_sufficiency=str(evaluated["evidence_sufficiency"]),
            summary=full_summary,
            created_at=completed_at,
        )

        self._repo.save_completed_result(
            session_id=session.id,
            completed_at=completed_at,
            result_row=result_row,
        )

        # Recompute structured skill profile from persisted completed assessments
        all_results = self._repo.list_client_results(session.client_id)
        profile = aggregate_skill_profile(
            client_id=session.client_id,
            completed_results=[row.summary for row in all_results],
        )
        self._repo.upsert_skill_profile(session.client_id, profile)

        return AssessmentResultResponse(**full_summary)

    def get_session_results(
        self,
        *,
        session_id: str,
        session_token: str | None,
        client_id: str,
    ) -> AssessmentResultResponse:
        """Retrieve results for a completed assessment session."""
        session = self._authorize_session(
            session_id=session_id,
            session_token=session_token,
            client_id=client_id,
        )
        if session.status != "completed":
            raise AppError(
                message="Results are unavailable until the assessment is completed.",
                code="ASSESSMENT_NOT_COMPLETED",
                status_code=status.HTTP_409_CONFLICT,
            )

        result = self._repo.get_result(session.id)
        if result is None:
            raise AppError(
                message="Completed assessment result record was not found.",
                code="RESULT_NOT_FOUND",
                status_code=status.HTTP_404_NOT_FOUND,
            )
        return AssessmentResultResponse(**result.summary)

    def get_client_history(self, *, client_id: str) -> AssessmentHistoryResponse:
        """List completed assessment history scoped to an anonymous client ID."""
        rows = self._repo.list_client_results(client_id)
        entries = [
            AssessmentHistoryEntry(
                session_id=row.session_id,
                assessment_id=row.assessment_id,
                assessment_title=str(row.summary.get("assessment_title", row.assessment_id)),
                overall_score=row.overall_score,
                raw_accuracy=row.raw_accuracy,
                demonstrated_level=row.demonstrated_level,
                evidence_sufficiency=row.evidence_sufficiency,
                questions_answered=int(row.summary.get("questions_answered", 0)),
                questions_planned=int(row.summary.get("questions_planned", 0)),
                is_incomplete=bool(row.summary.get("is_incomplete", False)),
                completed_at=row.created_at,
            )
            for row in rows
        ]
        return AssessmentHistoryResponse(client_id=client_id, sessions=entries)

    def get_client_skill_profile(self, *, client_id: str) -> StudentSkillProfileResponse:
        """Retrieve persisted or freshly synthesized skill profile for a client ID."""
        stored = self._repo.get_skill_profile(client_id)
        if stored is not None:
            return StudentSkillProfileResponse(**stored)

        rows = self._repo.list_client_results(client_id)
        profile = aggregate_skill_profile(
            client_id=client_id,
            completed_results=[row.summary for row in rows],
        )
        return StudentSkillProfileResponse(**profile)
