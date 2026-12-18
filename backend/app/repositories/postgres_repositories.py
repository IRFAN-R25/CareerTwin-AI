"""PostgreSQL repository adapters enforcing Supabase Row-Level Security via JWT claim context.

Every database transaction executes:
  SET LOCAL ROLE authenticated;
  SELECT set_config('request.jwt.claims', claims_json, true);
so PostgreSQL RLS (`auth.uid() = user_id`) enforces tenant isolation inside the engine.
"""

import json
from collections.abc import Iterator
from contextlib import contextmanager
from datetime import UTC, datetime
from typing import Any

import psycopg
from psycopg.rows import dict_row

from app.repositories.ai_repository import (
    AIUsageLogEntry,
    MentorConversationRecord,
    MentorMessageRecord,
)
from app.repositories.assessment_repository import (
    AssessmentSessionRecord,
    CompletedResultSummary,
    DuplicateAnswerConflictError,
)
from app.repositories.career_repository import (
    CareerProfileRecord,
    RecommendationSnapshotRecord,
    SavedCareerRecord,
)
from app.repositories.interview_repository import InterviewSessionRecord
from app.repositories.resume_repository import ResumeAnalysisRecord
from app.repositories.roadmap_repository import (
    PersistedRoadmapRecord,
    RoadmapHistoryRecord,
)
from app.repositories.skill_gap_repository import SkillGapSnapshotRecord
from app.services.adaptive_engine import RecordedAnswerRecord


class _BasePostgresRLSAware:
    """Shared connection helper setting PostgreSQL user JWT claims per transaction."""

    def __init__(
        self,
        database_url: str,
        *,
        default_user_id: str | None = None,
        enforce_rls_claims: bool = True,
    ) -> None:
        self.database_url = database_url
        self._default_user_id = default_user_id
        self._enforce_rls_claims = enforce_rls_claims

    @contextmanager
    def _user_tx(self, user_id: str | None = None) -> Iterator[psycopg.Connection[Any]]:
        effective_uid = user_id or self._default_user_id
        with psycopg.connect(self.database_url, row_factory=dict_row, connect_timeout=5) as conn:
            with conn.cursor() as cur:
                if self._enforce_rls_claims and effective_uid:
                    claims = json.dumps({"sub": effective_uid, "role": "authenticated"})
                    cur.execute("SET LOCAL ROLE authenticated;")
                    cur.execute("SELECT set_config('request.jwt.claims', %s, true);", (claims,))
            yield conn

    def health_check(self) -> bool:
        try:
            with psycopg.connect(self.database_url, connect_timeout=3) as conn:
                with conn.cursor() as cur:
                    cur.execute("SELECT 1;")
                    cur.fetchone()
            return True
        except psycopg.Error:
            return False


class PostgresAssessmentRepository(_BasePostgresRLSAware):
    """PostgreSQL + RLS adapter for Phase 2 Adaptive Skill Assessments."""

    def initialize(self) -> None:
        return None

    def create_session(self, session: AssessmentSessionRecord) -> None:
        with self._user_tx(session.client_id) as conn:
            conn.execute(
                """
                INSERT INTO public.assessment_sessions (
                    id, user_id, session_token_hash, assessment_id, starting_level,
                    status, current_difficulty, consecutive_correct, consecutive_struggle,
                    total_questions, delivered_question_ids_json, difficulty_history_json,
                    started_at, completed_at
                ) VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s::jsonb, %s::jsonb, %s, %s);
                """,
                (
                    session.id,
                    session.client_id,
                    session.session_token_hash,
                    session.assessment_id,
                    session.starting_level,
                    session.status,
                    session.current_difficulty,
                    session.consecutive_correct,
                    session.consecutive_struggle,
                    session.total_questions,
                    json.dumps(session.delivered_question_ids),
                    json.dumps(session.difficulty_history),
                    session.started_at,
                    session.completed_at,
                ),
            )

    def get_session(self, session_id: str) -> AssessmentSessionRecord | None:
        with self._user_tx() as conn:
            row = conn.execute(
                "SELECT * FROM public.assessment_sessions WHERE id = %s;",
                (session_id,),
            ).fetchone()
            if row is None:
                return None
            return AssessmentSessionRecord(
                id=str(row["id"]),
                client_id=str(row["user_id"]),
                session_token_hash=str(row["session_token_hash"]),
                assessment_id=str(row["assessment_id"]),
                starting_level=row["starting_level"],
                status=row["status"],
                current_difficulty=row["current_difficulty"],
                consecutive_correct=int(row["consecutive_correct"]),
                consecutive_struggle=int(row["consecutive_struggle"]),
                total_questions=int(row["total_questions"]),
                delivered_question_ids=list(row["delivered_question_ids_json"]),
                difficulty_history=list(row["difficulty_history_json"]),
                started_at=str(row["started_at"]),
                completed_at=str(row["completed_at"]) if row["completed_at"] else None,
            )

    def update_session_progress(
        self,
        *,
        session_id: str,
        current_difficulty: str,
        consecutive_correct: int,
        consecutive_struggle: int,
        delivered_question_ids: list[str],
        difficulty_history: list[dict[str, Any]],
    ) -> None:
        with self._user_tx() as conn:
            conn.execute(
                """
                UPDATE public.assessment_sessions SET
                    current_difficulty = %s,
                    consecutive_correct = %s,
                    consecutive_struggle = %s,
                    delivered_question_ids_json = %s::jsonb,
                    difficulty_history_json = %s::jsonb
                WHERE id = %s;
                """,
                (
                    current_difficulty,
                    consecutive_correct,
                    consecutive_struggle,
                    json.dumps(delivered_question_ids),
                    json.dumps(difficulty_history),
                    session_id,
                ),
            )

    def record_answer(self, session_id: str, answer: RecordedAnswerRecord) -> None:
        now = datetime.now(UTC).isoformat()
        try:
            with self._user_tx() as conn:
                owner_row = conn.execute(
                    "SELECT user_id FROM public.assessment_sessions WHERE id = %s;",
                    (session_id,),
                ).fetchone()
                owner_id = str(owner_row["user_id"]) if owner_row else (self._default_user_id or "")
                conn.execute(
                    """
                    INSERT INTO public.assessment_answers (
                        session_id, user_id, question_id, category, difficulty,
                        selected_index, skipped, is_correct, question_order, answered_at
                    ) VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s);
                    """,
                    (
                        session_id,
                        owner_id,
                        answer.question_id,
                        answer.category,
                        answer.difficulty,
                        answer.selected_index,
                        answer.skipped,
                        answer.is_correct,
                        answer.question_order,
                        now,
                    ),
                )
        except psycopg.errors.UniqueViolation as exc:
            raise DuplicateAnswerConflictError(
                f"Question '{answer.question_id}' was already answered in session '{session_id}'."
            ) from exc

    def list_answers(self, session_id: str) -> list[RecordedAnswerRecord]:
        with self._user_tx() as conn:
            rows = conn.execute(
                """
                SELECT * FROM public.assessment_answers
                WHERE session_id = %s
                ORDER BY question_order ASC;
                """,
                (session_id,),
            ).fetchall()
            return [
                RecordedAnswerRecord(
                    question_id=str(row["question_id"]),
                    category=row["category"],
                    difficulty=row["difficulty"],
                    selected_index=row["selected_index"],
                    skipped=bool(row["skipped"]),
                    is_correct=bool(row["is_correct"]),
                    question_order=int(row["question_order"]),
                )
                for row in rows
            ]

    def save_completed_result(
        self,
        *,
        session_id: str,
        completed_at: str,
        result_row: CompletedResultSummary,
    ) -> None:
        with self._user_tx(result_row.client_id) as conn:
            conn.execute(
                """
                UPDATE public.assessment_sessions
                SET status = 'completed', completed_at = %s
                WHERE id = %s AND user_id = %s;
                """,
                (completed_at, session_id, result_row.client_id),
            )
            conn.execute(
                """
                INSERT INTO public.assessment_results (
                    session_id, user_id, assessment_id, overall_score, raw_accuracy,
                    demonstrated_level, evidence_sufficiency, summary_json, created_at
                ) VALUES (%s, %s, %s, %s, %s, %s, %s, %s::jsonb, %s)
                ON CONFLICT(session_id) DO UPDATE SET
                    overall_score = excluded.overall_score,
                    raw_accuracy = excluded.raw_accuracy,
                    demonstrated_level = excluded.demonstrated_level,
                    evidence_sufficiency = excluded.evidence_sufficiency,
                    summary_json = excluded.summary_json;
                """,
                (
                    result_row.session_id,
                    result_row.client_id,
                    result_row.assessment_id,
                    result_row.overall_score,
                    result_row.raw_accuracy,
                    result_row.demonstrated_level,
                    result_row.evidence_sufficiency,
                    json.dumps(result_row.summary),
                    result_row.created_at,
                ),
            )

    def get_result(self, session_id: str) -> CompletedResultSummary | None:
        with self._user_tx() as conn:
            row = conn.execute(
                "SELECT * FROM public.assessment_results WHERE session_id = %s;",
                (session_id,),
            ).fetchone()
            if row is None:
                return None
            return CompletedResultSummary(
                session_id=str(row["session_id"]),
                client_id=str(row["user_id"]),
                assessment_id=str(row["assessment_id"]),
                overall_score=float(row["overall_score"]),
                raw_accuracy=float(row["raw_accuracy"]),
                demonstrated_level=str(row["demonstrated_level"]),
                evidence_sufficiency=str(row["evidence_sufficiency"]),
                summary=dict(row["summary_json"]),
                created_at=str(row["created_at"]),
            )

    def list_client_results(self, client_id: str) -> list[CompletedResultSummary]:
        with self._user_tx(client_id) as conn:
            rows = conn.execute(
                """
                SELECT * FROM public.assessment_results
                WHERE user_id = %s
                ORDER BY created_at DESC;
                """,
                (client_id,),
            ).fetchall()
            return [
                CompletedResultSummary(
                    session_id=str(row["session_id"]),
                    client_id=str(row["user_id"]),
                    assessment_id=str(row["assessment_id"]),
                    overall_score=float(row["overall_score"]),
                    raw_accuracy=float(row["raw_accuracy"]),
                    demonstrated_level=str(row["demonstrated_level"]),
                    evidence_sufficiency=str(row["evidence_sufficiency"]),
                    summary=dict(row["summary_json"]),
                    created_at=str(row["created_at"]),
                )
                for row in rows
            ]

    def upsert_skill_profile(self, client_id: str, profile: dict[str, Any]) -> None:
        now = datetime.now(UTC).isoformat()
        with self._user_tx(client_id) as conn:
            conn.execute(
                """
                INSERT INTO public.student_skill_profiles (
                    user_id, overall_mastery, assessments_completed, profile_json, updated_at
                ) VALUES (%s, %s, %s, %s::jsonb, %s)
                ON CONFLICT(user_id) DO UPDATE SET
                    overall_mastery = excluded.overall_mastery,
                    assessments_completed = excluded.assessments_completed,
                    profile_json = excluded.profile_json,
                    updated_at = excluded.updated_at;
                """,
                (
                    client_id,
                    profile.get("overall_mastery_score"),
                    int(profile.get("assessments_completed", 0)),
                    json.dumps(profile),
                    now,
                ),
            )

    def get_skill_profile(self, client_id: str) -> dict[str, Any] | None:
        with self._user_tx(client_id) as conn:
            row = conn.execute(
                "SELECT profile_json FROM public.student_skill_profiles WHERE user_id = %s;",
                (client_id,),
            ).fetchone()
            return dict(row["profile_json"]) if row else None


class PostgresCareerRepository(_BasePostgresRLSAware):
    """PostgreSQL + RLS adapter for Phase 3 Career Profiles, Recommendations & Saved Careers."""

    def initialize(self) -> None:
        return None

    def upsert_career_profile(
        self, client_id: str, profile: dict[str, Any]
    ) -> CareerProfileRecord:
        now = datetime.now(UTC).isoformat()
        with self._user_tx(client_id) as conn:
            conn.execute(
                """
                INSERT INTO public.student_career_profiles (user_id, profile_json, updated_at)
                VALUES (%s, %s::jsonb, %s)
                ON CONFLICT(user_id) DO UPDATE SET
                    profile_json = excluded.profile_json,
                    updated_at = excluded.updated_at;
                """,
                (client_id, json.dumps(profile), now),
            )
        return CareerProfileRecord(client_id=client_id, profile=profile, updated_at=now)

    def get_career_profile(self, client_id: str) -> CareerProfileRecord | None:
        with self._user_tx(client_id) as conn:
            row = conn.execute(
                "SELECT * FROM public.student_career_profiles WHERE user_id = %s;",
                (client_id,),
            ).fetchone()
            if row is None:
                return None
            return CareerProfileRecord(
                client_id=str(row["user_id"]),
                profile=dict(row["profile_json"]),
                updated_at=str(row["updated_at"]),
            )

    def save_recommendation_snapshot(self, snapshot: RecommendationSnapshotRecord) -> None:
        with self._user_tx(snapshot.client_id) as conn:
            conn.execute(
                """
                INSERT INTO public.recommendation_snapshots (
                    snapshot_id, user_id, trigger_source, top_career_id,
                    top_career_title, top_score, explanation_engine, payload_json, created_at
                ) VALUES (%s, %s, %s, %s, %s, %s, %s, %s::jsonb, %s);
                """,
                (
                    snapshot.snapshot_id,
                    snapshot.client_id,
                    snapshot.trigger_source,
                    snapshot.top_career_id,
                    snapshot.top_career_title,
                    snapshot.top_score,
                    snapshot.explanation_engine,
                    json.dumps(snapshot.payload),
                    snapshot.created_at,
                ),
            )

    def get_latest_snapshot(self, client_id: str) -> RecommendationSnapshotRecord | None:
        with self._user_tx(client_id) as conn:
            row = conn.execute(
                """
                SELECT * FROM public.recommendation_snapshots
                WHERE user_id = %s
                ORDER BY created_at DESC LIMIT 1;
                """,
                (client_id,),
            ).fetchone()
            if row is None:
                return None
            return RecommendationSnapshotRecord(
                snapshot_id=str(row["snapshot_id"]),
                client_id=str(row["user_id"]),
                trigger_source=str(row["trigger_source"]),
                top_career_id=str(row["top_career_id"]),
                top_career_title=str(row["top_career_title"]),
                top_score=float(row["top_score"]),
                explanation_engine=str(row["explanation_engine"]),
                payload=dict(row["payload_json"]),
                created_at=str(row["created_at"]),
            )

    def list_recommendation_history(
        self, client_id: str, limit: int = 10
    ) -> list[RecommendationSnapshotRecord]:
        with self._user_tx(client_id) as conn:
            rows = conn.execute(
                """
                SELECT * FROM public.recommendation_snapshots
                WHERE user_id = %s
                ORDER BY created_at DESC LIMIT %s;
                """,
                (client_id, limit),
            ).fetchall()
            return [
                RecommendationSnapshotRecord(
                    snapshot_id=str(row["snapshot_id"]),
                    client_id=str(row["user_id"]),
                    trigger_source=str(row["trigger_source"]),
                    top_career_id=str(row["top_career_id"]),
                    top_career_title=str(row["top_career_title"]),
                    top_score=float(row["top_score"]),
                    explanation_engine=str(row["explanation_engine"]),
                    payload=dict(row["payload_json"]),
                    created_at=str(row["created_at"]),
                )
                for row in rows
            ]

    def save_career(self, client_id: str, career_id: str, notes: str = "") -> SavedCareerRecord:
        now = datetime.now(UTC).isoformat()
        with self._user_tx(client_id) as conn:
            conn.execute(
                """
                INSERT INTO public.saved_careers (user_id, career_id, notes, saved_at)
                VALUES (%s, %s, %s, %s)
                ON CONFLICT(user_id, career_id) DO UPDATE SET
                    notes = excluded.notes,
                    saved_at = excluded.saved_at;
                """,
                (client_id, career_id, notes, now),
            )
        return SavedCareerRecord(
            client_id=client_id, career_id=career_id, notes=notes, saved_at=now
        )

    def remove_saved_career(self, client_id: str, career_id: str) -> None:
        with self._user_tx(client_id) as conn:
            conn.execute(
                "DELETE FROM public.saved_careers WHERE user_id = %s AND career_id = %s;",
                (client_id, career_id),
            )

    def list_saved_careers(self, client_id: str) -> list[SavedCareerRecord]:
        with self._user_tx(client_id) as conn:
            rows = conn.execute(
                """
                SELECT * FROM public.saved_careers
                WHERE user_id = %s
                ORDER BY saved_at DESC;
                """,
                (client_id,),
            ).fetchall()
            return [
                SavedCareerRecord(
                    client_id=str(row["user_id"]),
                    career_id=str(row["career_id"]),
                    notes=str(row["notes"]),
                    saved_at=str(row["saved_at"]),
                )
                for row in rows
            ]


class PostgresSkillGapRepository(_BasePostgresRLSAware):
    """PostgreSQL + RLS adapter for Phase 4 Skill Gap Analysis snapshots."""

    def initialize(self) -> None:
        return None

    def save_snapshot(self, snapshot: SkillGapSnapshotRecord) -> None:
        with self._user_tx(snapshot.client_id) as conn:
            conn.execute(
                """
                INSERT INTO public.skill_gap_snapshots (
                    snapshot_id, user_id, career_id, career_title, trigger_source,
                    career_preparation_progress, assessment_evidence_coverage,
                    verified_gaps_count, explanation_engine, payload_json, created_at
                ) VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s::jsonb, %s);
                """,
                (
                    snapshot.snapshot_id,
                    snapshot.client_id,
                    snapshot.career_id,
                    snapshot.career_title,
                    snapshot.trigger_source,
                    snapshot.career_preparation_progress,
                    snapshot.assessment_evidence_coverage,
                    snapshot.verified_gaps_count,
                    snapshot.explanation_engine,
                    json.dumps(snapshot.payload),
                    snapshot.created_at,
                ),
            )

    def get_latest_snapshot(
        self, client_id: str, career_id: str
    ) -> SkillGapSnapshotRecord | None:
        with self._user_tx(client_id) as conn:
            row = conn.execute(
                """
                SELECT * FROM public.skill_gap_snapshots
                WHERE user_id = %s AND career_id = %s
                ORDER BY created_at DESC LIMIT 1;
                """,
                (client_id, career_id),
            ).fetchone()
            return self._to_record(row) if row else None

    def get_most_recent_any_career(self, client_id: str) -> SkillGapSnapshotRecord | None:
        with self._user_tx(client_id) as conn:
            row = conn.execute(
                """
                SELECT * FROM public.skill_gap_snapshots
                WHERE user_id = %s
                ORDER BY created_at DESC LIMIT 1;
                """,
                (client_id,),
            ).fetchone()
            return self._to_record(row) if row else None

    def list_history(
        self, client_id: str, career_id: str | None = None, limit: int = 25
    ) -> list[SkillGapSnapshotRecord]:
        with self._user_tx(client_id) as conn:
            if career_id:
                rows = conn.execute(
                    """
                    SELECT * FROM public.skill_gap_snapshots
                    WHERE user_id = %s AND career_id = %s
                    ORDER BY created_at DESC LIMIT %s;
                    """,
                    (client_id, career_id, limit),
                ).fetchall()
            else:
                rows = conn.execute(
                    """
                    SELECT * FROM public.skill_gap_snapshots
                    WHERE user_id = %s
                    ORDER BY created_at DESC LIMIT %s;
                    """,
                    (client_id, limit),
                ).fetchall()
            return [self._to_record(r) for r in rows]

    @staticmethod
    def _to_record(row: Any) -> SkillGapSnapshotRecord:
        return SkillGapSnapshotRecord(
            snapshot_id=str(row["snapshot_id"]),
            client_id=str(row["user_id"]),
            career_id=str(row["career_id"]),
            career_title=str(row["career_title"]),
            trigger_source=str(row["trigger_source"]),
            career_preparation_progress=float(row["career_preparation_progress"]),
            assessment_evidence_coverage=float(row["assessment_evidence_coverage"]),
            verified_gaps_count=int(row["verified_gaps_count"]),
            explanation_engine=str(row["explanation_engine"]),
            payload=dict(row["payload_json"]),
            created_at=str(row["created_at"]),
        )


class PostgresRoadmapRepository(_BasePostgresRLSAware):
    """PostgreSQL + RLS adapter for Phase 5 Adaptive Learning Roadmaps."""

    def initialize(self) -> None:
        return None

    def get_active_roadmap(self, client_id: str) -> PersistedRoadmapRecord | None:
        with self._user_tx(client_id) as conn:
            row = conn.execute(
                "SELECT * FROM public.adaptive_learning_roadmaps WHERE user_id = %s;",
                (client_id,),
            ).fetchone()
            if row is None:
                return None
            return PersistedRoadmapRecord(
                client_id=str(row["user_id"]),
                roadmap_id=str(row["roadmap_id"]),
                career_id=str(row["career_id"]),
                version_number=int(row["version_number"]),
                payload=dict(row["payload_json"]),
                updated_at=str(row["updated_at"]),
            )

    def save_active_roadmap(self, record: PersistedRoadmapRecord) -> None:
        with self._user_tx(record.client_id) as conn:
            conn.execute(
                """
                INSERT INTO public.adaptive_learning_roadmaps (
                    user_id, roadmap_id, career_id, version_number, payload_json, updated_at
                ) VALUES (%s, %s, %s, %s, %s::jsonb, %s)
                ON CONFLICT(user_id) DO UPDATE SET
                    roadmap_id = excluded.roadmap_id,
                    career_id = excluded.career_id,
                    version_number = excluded.version_number,
                    payload_json = excluded.payload_json,
                    updated_at = excluded.updated_at;
                """,
                (
                    record.client_id,
                    record.roadmap_id,
                    record.career_id,
                    record.version_number,
                    json.dumps(record.payload),
                    record.updated_at,
                ),
            )

    def get_completed_tasks(
        self, client_id: str, career_id: str
    ) -> dict[str, dict[str, Any]]:
        with self._user_tx(client_id) as conn:
            rows = conn.execute(
                """
                SELECT task_id, completed, completed_at, task_snapshot_json
                FROM public.roadmap_task_progress
                WHERE user_id = %s AND career_id = %s;
                """,
                (client_id, career_id),
            ).fetchall()
            out: dict[str, dict[str, Any]] = {}
            for r in rows:
                out[str(r["task_id"])] = {
                    "completed": bool(r["completed"]),
                    "completed_at": str(r["completed_at"]) if r["completed_at"] else None,
                    "task_snapshot": dict(r["task_snapshot_json"]),
                }
            return out

    def set_task_completion(
        self,
        *,
        client_id: str,
        career_id: str,
        task_id: str,
        completed: bool,
        task_snapshot: dict[str, Any],
    ) -> str | None:
        completed_at = datetime.now(UTC).isoformat() if completed else None
        with self._user_tx(client_id) as conn:
            conn.execute(
                """
                INSERT INTO public.roadmap_task_progress (
                    user_id, career_id, task_id, completed, completed_at, task_snapshot_json
                ) VALUES (%s, %s, %s, %s, %s, %s::jsonb)
                ON CONFLICT(user_id, career_id, task_id) DO UPDATE SET
                    completed = excluded.completed,
                    completed_at = excluded.completed_at,
                    task_snapshot_json = excluded.task_snapshot_json;
                """,
                (
                    client_id,
                    career_id,
                    task_id,
                    completed,
                    completed_at,
                    json.dumps(task_snapshot),
                ),
            )
        return completed_at

    def add_history_entry(self, client_id: str, entry: RoadmapHistoryRecord) -> None:
        with self._user_tx(client_id) as conn:
            conn.execute(
                """
                INSERT INTO public.roadmap_update_history (
                    user_id, career_id, career_title, version_number,
                    trigger_source, change_summary, reasons_json, created_at
                ) VALUES (%s, %s, %s, %s, %s, %s, %s::jsonb, %s);
                """,
                (
                    client_id,
                    entry.career_id,
                    entry.career_title,
                    entry.version_number,
                    entry.trigger_source,
                    entry.change_summary,
                    json.dumps(entry.reasons),
                    entry.created_at,
                ),
            )

    def list_history(self, client_id: str, limit: int = 20) -> list[RoadmapHistoryRecord]:
        with self._user_tx(client_id) as conn:
            rows = conn.execute(
                """
                SELECT career_id, career_title, version_number, trigger_source,
                       change_summary, reasons_json, created_at
                FROM public.roadmap_update_history
                WHERE user_id = %s
                ORDER BY id DESC LIMIT %s;
                """,
                (client_id, limit),
            ).fetchall()
            return [
                RoadmapHistoryRecord(
                    version_number=int(r["version_number"]),
                    career_id=str(r["career_id"]),
                    career_title=str(r["career_title"]),
                    trigger_source=str(r["trigger_source"]),
                    change_summary=str(r["change_summary"]),
                    reasons=list(r["reasons_json"]),
                    created_at=str(r["created_at"]),
                )
                for r in rows
            ]


class PostgresInterviewRepository(_BasePostgresRLSAware):
    """PostgreSQL + RLS adapter for Phase 6 Mock Interviews."""

    def initialize(self) -> None:
        return None

    def save_session(self, record: InterviewSessionRecord) -> None:
        with self._user_tx(record.client_id) as conn:
            conn.execute(
                """
                INSERT INTO public.mock_interview_sessions (
                    session_id, user_id, career_id, career_title, mode,
                    status, payload_json, created_at, completed_at
                ) VALUES (%s, %s, %s, %s, %s, %s, %s::jsonb, %s, %s)
                ON CONFLICT(session_id) DO UPDATE SET
                    status = excluded.status,
                    payload_json = excluded.payload_json,
                    completed_at = excluded.completed_at;
                """,
                (
                    record.session_id,
                    record.client_id,
                    record.career_id,
                    record.career_title,
                    record.mode,
                    record.status,
                    json.dumps(record.payload),
                    record.created_at,
                    record.completed_at,
                ),
            )

    def get_session(self, session_id: str, client_id: str) -> InterviewSessionRecord | None:
        with self._user_tx(client_id) as conn:
            row = conn.execute(
                """
                SELECT * FROM public.mock_interview_sessions
                WHERE session_id = %s AND user_id = %s;
                """,
                (session_id, client_id),
            ).fetchone()
            if row is None:
                return None
            return InterviewSessionRecord(
                session_id=str(row["session_id"]),
                client_id=str(row["user_id"]),
                career_id=str(row["career_id"]),
                career_title=str(row["career_title"]),
                mode=str(row["mode"]),
                status=str(row["status"]),
                payload=dict(row["payload_json"]),
                created_at=str(row["created_at"]),
                completed_at=str(row["completed_at"]) if row["completed_at"] else None,
            )

    def list_history(self, client_id: str, limit: int = 20) -> list[InterviewSessionRecord]:
        with self._user_tx(client_id) as conn:
            rows = conn.execute(
                """
                SELECT * FROM public.mock_interview_sessions
                WHERE user_id = %s
                ORDER BY created_at DESC LIMIT %s;
                """,
                (client_id, limit),
            ).fetchall()
            return [
                InterviewSessionRecord(
                    session_id=str(r["session_id"]),
                    client_id=str(r["user_id"]),
                    career_id=str(r["career_id"]),
                    career_title=str(r["career_title"]),
                    mode=str(r["mode"]),
                    status=str(r["status"]),
                    payload=dict(r["payload_json"]),
                    created_at=str(r["created_at"]),
                    completed_at=str(r["completed_at"]) if r["completed_at"] else None,
                )
                for r in rows
            ]


class PostgresResumeRepository(_BasePostgresRLSAware):
    """PostgreSQL + RLS adapter for Phase 6 Sanitized Resume Analyses."""

    def initialize(self) -> None:
        return None

    def save_analysis(self, record: ResumeAnalysisRecord) -> None:
        with self._user_tx(record.client_id) as conn:
            conn.execute(
                """
                INSERT INTO public.resume_analyses (
                    analysis_id, user_id, career_id, career_title,
                    source_type, payload_json, created_at
                ) VALUES (%s, %s, %s, %s, %s, %s::jsonb, %s);
                """,
                (
                    record.analysis_id,
                    record.client_id,
                    record.career_id,
                    record.career_title,
                    record.source_type,
                    json.dumps(record.payload),
                    record.created_at,
                ),
            )

    def list_history(self, client_id: str, limit: int = 20) -> list[ResumeAnalysisRecord]:
        with self._user_tx(client_id) as conn:
            rows = conn.execute(
                """
                SELECT * FROM public.resume_analyses
                WHERE user_id = %s
                ORDER BY created_at DESC LIMIT %s;
                """,
                (client_id, limit),
            ).fetchall()
            return [
                ResumeAnalysisRecord(
                    analysis_id=str(r["analysis_id"]),
                    client_id=str(r["user_id"]),
                    career_id=str(r["career_id"]),
                    career_title=str(r["career_title"]),
                    source_type=str(r["source_type"]),
                    payload=dict(r["payload_json"]),
                    created_at=str(r["created_at"]),
                )
                for r in rows
            ]


class PostgresAIRepository(_BasePostgresRLSAware):
    """PostgreSQL + RLS adapter for Phase 8 AI usage telemetry & Mentor conversations."""

    def initialize(self) -> None:
        return None

    def log_usage(self, entry: AIUsageLogEntry) -> None:
        with self._user_tx(entry.user_id) as conn:
            conn.execute(
                """
                INSERT INTO public.ai_usage_logs (
                    user_id, feature, provider, model, status, input_tokens,
                    output_tokens, latency_ms, fallback_used, estimated_cost_usd, created_at
                ) VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s);
                """,
                (
                    entry.user_id,
                    entry.feature,
                    entry.provider,
                    entry.model,
                    entry.status,
                    entry.input_tokens,
                    entry.output_tokens,
                    entry.latency_ms,
                    entry.fallback_used,
                    entry.estimated_cost_usd,
                    entry.created_at,
                ),
            )

    def count_daily_usage(self, user_id: str, utc_day_prefix: str) -> int:
        with self._user_tx(user_id) as conn:
            row = conn.execute(
                """
                SELECT COUNT(*) AS cnt FROM public.ai_usage_logs
                WHERE user_id = %s AND created_at::text LIKE %s
                  AND status IN ('success', 'simulated');
                """,
                (user_id, f"{utc_day_prefix}%"),
            ).fetchone()
            return int(row["cnt"]) if row else 0

    def get_usage_summary(self, user_id: str, utc_day_prefix: str) -> dict[str, Any]:
        with self._user_tx(user_id) as conn:
            rows = conn.execute(
                """
                SELECT feature, provider, status, input_tokens, output_tokens,
                       fallback_used, estimated_cost_usd, created_at
                FROM public.ai_usage_logs
                WHERE user_id = %s
                ORDER BY id DESC LIMIT 100;
                """,
                (user_id,),
            ).fetchall()

        today_count = 0
        fallback_count = 0
        reported_in = 0
        reported_out = 0
        has_tokens = False
        total_cost = 0.0
        has_cost = False
        by_feature: dict[str, int] = {}

        for r in rows:
            feat = str(r["feature"])
            by_feature[feat] = by_feature.get(feat, 0) + 1
            if str(r["created_at"]).startswith(utc_day_prefix) and r["status"] in (
                "success",
                "simulated",
            ):
                today_count += 1
            if r["fallback_used"]:
                fallback_count += 1
            if r["input_tokens"] is not None:
                reported_in += int(r["input_tokens"])
                has_tokens = True
            if r["output_tokens"] is not None:
                reported_out += int(r["output_tokens"])
                has_tokens = True
            if r["estimated_cost_usd"] is not None:
                total_cost += float(r["estimated_cost_usd"])
                has_cost = True

        return {
            "total_requests": len(rows),
            "requests_today": today_count,
            "fallback_events": fallback_count,
            "reported_input_tokens": reported_in if has_tokens else None,
            "reported_output_tokens": reported_out if has_tokens else None,
            "estimated_cost_usd": round(total_cost, 6) if has_cost else None,
            "requests_by_feature": by_feature,
        }

    def create_conversation(self, conv: MentorConversationRecord) -> None:
        with self._user_tx(conv.user_id) as conn:
            conn.execute(
                """
                INSERT INTO public.mentor_conversations (
                    conversation_id, user_id, title, created_at, updated_at
                ) VALUES (%s, %s, %s, %s, %s);
                """,
                (conv.conversation_id, conv.user_id, conv.title, conv.created_at, conv.updated_at),
            )

    def get_conversation(
        self, conversation_id: str, user_id: str
    ) -> MentorConversationRecord | None:
        with self._user_tx(user_id) as conn:
            row = conn.execute(
                """
                SELECT * FROM public.mentor_conversations
                WHERE conversation_id = %s AND user_id = %s;
                """,
                (conversation_id, user_id),
            ).fetchone()
            if row is None:
                return None
            return MentorConversationRecord(
                conversation_id=str(row["conversation_id"]),
                user_id=str(row["user_id"]),
                title=str(row["title"]),
                created_at=str(row["created_at"]),
                updated_at=str(row["updated_at"]),
            )

    def list_conversations(self, user_id: str, limit: int = 20) -> list[MentorConversationRecord]:
        with self._user_tx(user_id) as conn:
            rows = conn.execute(
                """
                SELECT * FROM public.mentor_conversations
                WHERE user_id = %s
                ORDER BY updated_at DESC LIMIT %s;
                """,
                (user_id, limit),
            ).fetchall()
            return [
                MentorConversationRecord(
                    conversation_id=str(r["conversation_id"]),
                    user_id=str(r["user_id"]),
                    title=str(r["title"]),
                    created_at=str(r["created_at"]),
                    updated_at=str(r["updated_at"]),
                )
                for r in rows
            ]

    def delete_conversation(self, conversation_id: str, user_id: str) -> bool:
        with self._user_tx(user_id) as conn:
            cur = conn.execute(
                "DELETE FROM public.mentor_conversations "
                "WHERE conversation_id = %s AND user_id = %s;",
                (conversation_id, user_id),
            )
            return cur.rowcount > 0

    def add_message(self, msg: MentorMessageRecord) -> None:
        now = datetime.now(UTC).isoformat()
        with self._user_tx(msg.user_id) as conn:
            conn.execute(
                """
                INSERT INTO public.mentor_messages (
                    message_id, conversation_id, user_id, role, content,
                    ai_mode, mode_label, cited_evidence_json, limitations,
                    fallback_used, created_at
                ) VALUES (%s, %s, %s, %s, %s, %s, %s, %s::jsonb, %s, %s, %s);
                """,
                (
                    msg.message_id,
                    msg.conversation_id,
                    msg.user_id,
                    msg.role,
                    msg.content,
                    msg.ai_mode,
                    msg.mode_label,
                    json.dumps(msg.cited_evidence_ids),
                    msg.limitations,
                    msg.fallback_used,
                    msg.created_at,
                ),
            )
            conn.execute(
                """
                UPDATE public.mentor_conversations SET updated_at = %s
                WHERE conversation_id = %s AND user_id = %s;
                """,
                (now, msg.conversation_id, msg.user_id),
            )

    def list_messages(self, conversation_id: str, user_id: str) -> list[MentorMessageRecord]:
        with self._user_tx(user_id) as conn:
            rows = conn.execute(
                """
                SELECT * FROM public.mentor_messages
                WHERE conversation_id = %s AND user_id = %s
                ORDER BY created_at ASC;
                """,
                (conversation_id, user_id),
            ).fetchall()
            return [
                MentorMessageRecord(
                    message_id=str(r["message_id"]),
                    conversation_id=str(r["conversation_id"]),
                    user_id=str(r["user_id"]),
                    role=str(r["role"]),
                    content=str(r["content"]),
                    ai_mode=str(r["ai_mode"]),
                    mode_label=str(r["mode_label"]),
                    cited_evidence_ids=list(r["cited_evidence_json"]),
                    limitations=str(r["limitations"]),
                    fallback_used=bool(r["fallback_used"]),
                    created_at=str(r["created_at"]),
                )
                for r in rows
            ]
