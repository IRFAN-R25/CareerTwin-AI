"""PostgreSQL repository adapters enforcing Supabase Row-Level Security via JWT claim context.

Every database transaction executes:
  SET LOCAL ROLE authenticated;
  SELECT set_config('request.jwt.claims', claims_json, true);
so PostgreSQL RLS (`auth.uid() = user_id`) enforces tenant isolation inside the engine.
"""

import json
import os
import queue
import threading
import uuid
from collections.abc import Iterator
from contextlib import contextmanager, suppress
from contextvars import ContextVar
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
from app.repositories.auth_repository import AccountPreferencesRecord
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

_PG_POOL_LOCK = threading.Lock()
_PG_CONNECTION_POOLS: dict[str, queue.LifoQueue[Any]] = {}
_REAL_PSYCOPG_CONNECT = psycopg.connect
_SHARED_PG_TX: ContextVar[tuple[str, str, Any] | None] = ContextVar(
    "_careertwin_shared_pg_tx", default=None
)


def _coerce_iso_ts(raw: Any) -> str:
    """Normalize Postgres TIMESTAMPTZ values to ISO-8601 strings."""
    if isinstance(raw, datetime):
        return raw.isoformat()
    return str(raw)


def _resolve_pool_size(default: int = 5) -> int:
    """Resolve PostgreSQL connection pool size from DATABASE_POOL_SIZE (clamped 1..50)."""
    raw = os.getenv("DATABASE_POOL_SIZE", "").strip()
    if not raw:
        return default
    try:
        return max(1, min(50, int(raw)))
    except ValueError:
        return default


def _get_pool(database_url: str) -> queue.LifoQueue[Any]:
    with _PG_POOL_LOCK:
        pool = _PG_CONNECTION_POOLS.get(database_url)
        if pool is None:
            pool = queue.LifoQueue(maxsize=_resolve_pool_size(default=5))
            _PG_CONNECTION_POOLS[database_url] = pool
        return pool


def _close_quietly(conn: Any) -> None:
    with suppress(Exception):
        conn.close()


def _pg_assessment_status(status: str) -> str:
    """Map domain status ('active') to PostgreSQL CHECK constraint ('in_progress')."""
    return "in_progress" if status == "active" else status


def _domain_assessment_status(status: str) -> str:
    """Map PostgreSQL status ('in_progress') back to domain status ('active')."""
    return "active" if status == "in_progress" else status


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

        shared = _SHARED_PG_TX.get()
        if (
            shared is not None
            and self._enforce_rls_claims
            and effective_uid
            and shared[0] == self.database_url
            and shared[1] == effective_uid
        ):
            yield shared[2]
            return

        # Preserve compatibility with test suites that monkeypatch psycopg.connect cleanly
        if psycopg.connect is not _REAL_PSYCOPG_CONNECT:
            with psycopg.connect(
                self.database_url, row_factory=dict_row, connect_timeout=8
            ) as conn:
                with conn.cursor() as cur:
                    if self._enforce_rls_claims and effective_uid:
                        claims = json.dumps({"sub": effective_uid, "role": "authenticated"})
                        cur.execute("SET LOCAL ROLE authenticated;")
                        cur.execute("SELECT set_config('request.jwt.claims', %s, true);", (claims,))
                yield conn
            return

        pool = _get_pool(self.database_url)
        conn: Any = None
        while not pool.empty():
            try:
                candidate = pool.get_nowait()
            except queue.Empty:
                break
            if getattr(candidate, "closed", True) or getattr(candidate, "broken", False):
                _close_quietly(candidate)
                continue
            conn = candidate
            break

        if conn is None:
            conn = psycopg.connect(self.database_url, row_factory=dict_row, connect_timeout=8)

        failed = False
        try:
            try:
                tx_ctx = conn.transaction()
                tx_ctx.__enter__()
            except psycopg.Error:
                _close_quietly(conn)
                conn = psycopg.connect(self.database_url, row_factory=dict_row, connect_timeout=8)
                tx_ctx = conn.transaction()
                tx_ctx.__enter__()

            try:
                try:
                    self._apply_pooled_claims(conn, effective_uid)
                except (psycopg.OperationalError, psycopg.InterfaceError):
                    tx_ctx.__exit__(None, None, None)
                    _close_quietly(conn)
                    conn = psycopg.connect(
                        self.database_url, row_factory=dict_row, connect_timeout=8
                    )
                    tx_ctx = conn.transaction()
                    tx_ctx.__enter__()
                    self._apply_pooled_claims(conn, effective_uid)
                yield conn
            except BaseException as exc:
                tx_ctx.__exit__(type(exc), exc, exc.__traceback__)
                raise
            else:
                tx_ctx.__exit__(None, None, None)
        except Exception:
            failed = True
            raise
        finally:
            if (
                failed
                or getattr(conn, "closed", True)
                or getattr(conn, "broken", False)
            ):
                _close_quietly(conn)
            else:
                try:
                    pool.put_nowait(conn)
                except queue.Full:
                    _close_quietly(conn)

    def _apply_pooled_claims(
        self, conn: psycopg.Connection[Any], effective_uid: str | None
    ) -> None:
        if not (self._enforce_rls_claims and effective_uid):
            return
        claims = json.dumps({"sub": effective_uid, "role": "authenticated"})
        with conn.cursor() as cur:
            cur.execute(
                "SELECT set_config('role', 'authenticated', true), "
                "set_config('request.jwt.claims', %s, true);",
                (claims,),
            )

    def health_check(self) -> bool:
        try:
            with self._user_tx(None) as conn:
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
                    _pg_assessment_status(session.status),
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
                status=_domain_assessment_status(str(row["status"])),
                current_difficulty=row["current_difficulty"],
                consecutive_correct=int(row["consecutive_correct"]),
                consecutive_struggle=int(row["consecutive_struggle"]),
                total_questions=int(row["total_questions"]),
                delivered_question_ids=list(row["delivered_question_ids_json"]),
                difficulty_history=list(row["difficulty_history_json"]),
                started_at=_coerce_iso_ts(row["started_at"]),
                completed_at=_coerce_iso_ts(row["completed_at"]) if row["completed_at"] else None,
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
                created_at=_coerce_iso_ts(row["created_at"]),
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
                    created_at=_coerce_iso_ts(row["created_at"]),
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
                updated_at=_coerce_iso_ts(row["updated_at"]),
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
                created_at=_coerce_iso_ts(row["created_at"]),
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
                    created_at=_coerce_iso_ts(row["created_at"]),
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
                    saved_at=_coerce_iso_ts(row["saved_at"]),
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

    def get_latest_any_career_snapshot(self, client_id: str) -> SkillGapSnapshotRecord | None:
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
            created_at=_coerce_iso_ts(row["created_at"]),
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
                updated_at=_coerce_iso_ts(row["updated_at"]),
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
                    "completed_at": (
                        _coerce_iso_ts(r["completed_at"]) if r["completed_at"] else None
                    ),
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
                    created_at=_coerce_iso_ts(r["created_at"]),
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
                created_at=_coerce_iso_ts(row["created_at"]),
                completed_at=_coerce_iso_ts(row["completed_at"]) if row["completed_at"] else None,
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
                    created_at=_coerce_iso_ts(r["created_at"]),
                    completed_at=(
                        _coerce_iso_ts(r["completed_at"]) if r["completed_at"] else None
                    ),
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
                    created_at=_coerce_iso_ts(r["created_at"]),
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
            if _coerce_iso_ts(r["created_at"]).startswith(utc_day_prefix) and r["status"] in (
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
                created_at=_coerce_iso_ts(row["created_at"]),
                updated_at=_coerce_iso_ts(row["updated_at"]),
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
                    created_at=_coerce_iso_ts(r["created_at"]),
                    updated_at=_coerce_iso_ts(r["updated_at"]),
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
                    created_at=_coerce_iso_ts(r["created_at"]),
                )
                for r in rows
            ]


def _coerce_json_field(raw: Any) -> Any:
    """Decode JSONB columns cleanly whether returned as native Python values or strings."""
    if raw is None or isinstance(raw, (dict, list)):
        return raw
    return json.loads(str(raw))


@contextmanager
def postgres_user_tx_scope(database_url: str, user_id: str) -> Iterator[None]:
    """Share one pooled RLS-scoped transaction across multi-repository reads."""
    if not database_url or not user_id or _SHARED_PG_TX.get() is not None:
        yield
        return
    base = _BasePostgresRLSAware(database_url, default_user_id=user_id, enforce_rls_claims=True)
    with base._user_tx(user_id) as conn:
        token = _SHARED_PG_TX.set((database_url, user_id, conn))
        try:
            yield
        finally:
            _SHARED_PG_TX.reset(token)


class PostgresAuthAndAccountRepository(_BasePostgresRLSAware):
    """PostgreSQL + RLS adapter for account preferences, export, import, and deletion."""

    def initialize(self) -> None:
        return None

    def get_preferences(
        self,
        user_id: str,
        default_display_name: str = "",
    ) -> AccountPreferencesRecord:
        now = datetime.now(UTC).isoformat()
        with self._user_tx(user_id) as conn:
            row = conn.execute(
                """
                SELECT user_id, display_name, daily_learning_minutes,
                       weekly_digest_enabled, telemetry_opt_in, updated_at
                FROM public.user_account_preferences
                WHERE user_id = %s;
                """,
                (user_id,),
            ).fetchone()
            if row is None:
                return AccountPreferencesRecord(
                    user_id=user_id,
                    display_name=default_display_name,
                    daily_learning_minutes=60,
                    weekly_digest_enabled=True,
                    telemetry_opt_in=False,
                    updated_at=now,
                )
            return AccountPreferencesRecord(
                user_id=str(row["user_id"]),
                display_name=str(row["display_name"]),
                daily_learning_minutes=int(row["daily_learning_minutes"]),
                weekly_digest_enabled=bool(row["weekly_digest_enabled"]),
                telemetry_opt_in=bool(row["telemetry_opt_in"]),
                updated_at=_coerce_iso_ts(row["updated_at"]),
            )

    def upsert_preferences(
        self,
        *,
        user_id: str,
        display_name: str,
        daily_learning_minutes: int,
        weekly_digest_enabled: bool,
        telemetry_opt_in: bool,
    ) -> AccountPreferencesRecord:
        now = datetime.now(UTC).isoformat()
        cleaned_name = display_name.strip()
        with self._user_tx(user_id) as conn:
            row = conn.execute(
                """
                INSERT INTO public.user_account_preferences (
                    user_id, display_name, daily_learning_minutes,
                    weekly_digest_enabled, telemetry_opt_in, updated_at
                ) VALUES (%s, %s, %s, %s, %s, %s)
                ON CONFLICT (user_id) DO UPDATE SET
                    display_name = EXCLUDED.display_name,
                    daily_learning_minutes = EXCLUDED.daily_learning_minutes,
                    weekly_digest_enabled = EXCLUDED.weekly_digest_enabled,
                    telemetry_opt_in = EXCLUDED.telemetry_opt_in,
                    updated_at = EXCLUDED.updated_at
                RETURNING updated_at;
                """,
                (
                    user_id,
                    cleaned_name,
                    daily_learning_minutes,
                    bool(weekly_digest_enabled),
                    bool(telemetry_opt_in),
                    now,
                ),
            ).fetchone()
            updated_at = _coerce_iso_ts(row["updated_at"]) if row else now
        return AccountPreferencesRecord(
            user_id=user_id,
            display_name=cleaned_name,
            daily_learning_minutes=daily_learning_minutes,
            weekly_digest_enabled=weekly_digest_enabled,
            telemetry_opt_in=telemetry_opt_in,
            updated_at=updated_at,
        )

    def has_workspace_import(self, user_id: str, source_client_id: str) -> bool:
        with self._user_tx(user_id) as conn:
            row = conn.execute(
                """
                SELECT 1 FROM public.workspace_imports
                WHERE user_id = %s AND source_client_id = %s;
                """,
                (user_id, source_client_id),
            ).fetchone()
            return row is not None

    def import_verified_workspace(
        self,
        *,
        user_id: str,
        source_client_id: str,
        workspace_bundle: dict[str, Any],
    ) -> dict[str, int]:
        """Transactionally persist a verified local SQLite workspace into PostgreSQL under RLS."""
        imported_counts: dict[str, int] = {}
        now = datetime.now(UTC).isoformat()

        with self._user_tx(user_id) as conn:
            cp = workspace_bundle.get("career_profile")
            if cp:
                conn.execute(
                    """
                    INSERT INTO public.student_career_profiles (user_id, profile_json, updated_at)
                    VALUES (%s, %s::jsonb, %s)
                    ON CONFLICT (user_id) DO NOTHING;
                    """,
                    (user_id, json.dumps(cp["profile"]), cp["updated_at"]),
                )
                imported_counts["student_career_profiles"] = 1

            sess_map: dict[str, str] = {}
            sessions = workspace_bundle.get("assessment_sessions", [])
            for srow in sessions:
                new_sid = str(uuid.uuid4())
                sess_map[str(srow["id"])] = new_sid
                conn.execute(
                    """
                    INSERT INTO public.assessment_sessions (
                        id, user_id, session_token_hash, assessment_id, starting_level,
                        status, current_difficulty, consecutive_correct, consecutive_struggle,
                        total_questions, delivered_question_ids_json, difficulty_history_json,
                        started_at, completed_at
                    ) VALUES (
                        %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s::jsonb, %s::jsonb, %s, %s
                    );
                    """,
                    (
                        new_sid,
                        user_id,
                        srow["session_token_hash"],
                        srow["assessment_id"],
                        srow["starting_level"],
                        _pg_assessment_status(str(srow["status"])),
                        srow["current_difficulty"],
                        int(srow["consecutive_correct"]),
                        int(srow["consecutive_struggle"]),
                        int(srow["total_questions"]),
                        json.dumps(srow["delivered_question_ids"]),
                        json.dumps(srow["difficulty_history"]),
                        srow["started_at"],
                        srow.get("completed_at") or None,
                    ),
                )
            if sessions:
                imported_counts["assessment_sessions"] = len(sessions)

            answers = workspace_bundle.get("assessment_answers", [])
            ans_count = 0
            for arow in answers:
                mapped_sid = sess_map.get(str(arow["session_id"]))
                if not mapped_sid:
                    continue
                conn.execute(
                    """
                    INSERT INTO public.assessment_answers (
                        session_id, user_id, question_id, category, difficulty,
                        selected_index, skipped, is_correct, question_order, answered_at
                    ) VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
                    ON CONFLICT (session_id, question_id) DO NOTHING;
                    """,
                    (
                        mapped_sid,
                        user_id,
                        arow["question_id"],
                        arow["category"],
                        arow["difficulty"],
                        arow["selected_index"],
                        bool(arow["skipped"]),
                        bool(arow["is_correct"]),
                        int(arow["question_order"]),
                        arow["answered_at"],
                    ),
                )
                ans_count += 1
            if ans_count:
                imported_counts["assessment_answers"] = ans_count

            results = workspace_bundle.get("assessment_results", [])
            res_count = 0
            for rrow in results:
                mapped_sid = sess_map.get(str(rrow["session_id"]))
                if not mapped_sid:
                    continue
                summary_obj = dict(rrow["summary"])
                summary_obj["session_id"] = mapped_sid
                conn.execute(
                    """
                    INSERT INTO public.assessment_results (
                        session_id, user_id, assessment_id, overall_score, raw_accuracy,
                        demonstrated_level, evidence_sufficiency, summary_json, created_at
                    ) VALUES (%s, %s, %s, %s, %s, %s, %s, %s::jsonb, %s)
                    ON CONFLICT (session_id) DO NOTHING;
                    """,
                    (
                        mapped_sid,
                        user_id,
                        rrow["assessment_id"],
                        float(rrow["overall_score"]),
                        float(rrow["raw_accuracy"]),
                        rrow["demonstrated_level"],
                        rrow["evidence_sufficiency"],
                        json.dumps(summary_obj),
                        rrow["created_at"],
                    ),
                )
                res_count += 1
            if res_count:
                imported_counts["assessment_results"] = res_count

            sp = workspace_bundle.get("skill_profile")
            if sp:
                sp_json = dict(sp["profile"])
                sp_json["client_id"] = user_id
                conn.execute(
                    """
                    INSERT INTO public.student_skill_profiles (
                        user_id, overall_mastery, assessments_completed, profile_json, updated_at
                    ) VALUES (%s, %s, %s, %s::jsonb, %s)
                    ON CONFLICT (user_id) DO NOTHING;
                    """,
                    (
                        user_id,
                        sp["overall_mastery"],
                        int(sp["assessments_completed"]),
                        json.dumps(sp_json),
                        sp["updated_at"],
                    ),
                )
                imported_counts["student_skill_profiles"] = 1

            saved = workspace_bundle.get("saved_careers", [])
            for sc in saved:
                conn.execute(
                    """
                    INSERT INTO public.saved_careers (user_id, career_id, notes, saved_at)
                    VALUES (%s, %s, %s, %s)
                    ON CONFLICT (user_id, career_id) DO NOTHING;
                    """,
                    (user_id, sc["career_id"], sc["notes"], sc["saved_at"]),
                )
            if saved:
                imported_counts["saved_careers"] = len(saved)

            rm = workspace_bundle.get("active_roadmap")
            if rm:
                rm_payload = dict(rm["payload"])
                rm_payload["client_id"] = user_id
                conn.execute(
                    """
                    INSERT INTO public.adaptive_learning_roadmaps (
                        user_id, roadmap_id, career_id, version_number, payload_json, updated_at
                    ) VALUES (%s, %s, %s, %s, %s::jsonb, %s)
                    ON CONFLICT (user_id) DO NOTHING;
                    """,
                    (
                        user_id,
                        str(uuid.uuid4()),
                        rm["career_id"],
                        int(rm["version_number"]),
                        json.dumps(rm_payload),
                        rm["updated_at"],
                    ),
                )
                imported_counts["learning_roadmaps"] = 1

            tasks = workspace_bundle.get("roadmap_task_progress", [])
            for tp in tasks:
                conn.execute(
                    """
                    INSERT INTO public.roadmap_task_progress (
                        user_id, career_id, task_id, completed, completed_at, task_snapshot_json
                    ) VALUES (%s, %s, %s, %s, %s, %s::jsonb)
                    ON CONFLICT (user_id, career_id, task_id) DO NOTHING;
                    """,
                    (
                        user_id,
                        tp["career_id"],
                        tp["task_id"],
                        bool(tp["completed"]),
                        tp.get("completed_at") or None,
                        json.dumps(tp["task_snapshot"]),
                    ),
                )
            if tasks:
                imported_counts["roadmap_task_progress"] = len(tasks)

            interviews = workspace_bundle.get("mock_interview_sessions", [])
            for iv in interviews:
                new_iv_id = str(uuid.uuid4())
                iv_payload = dict(iv["payload"])
                iv_payload["session_id"] = new_iv_id
                iv_payload["client_id"] = user_id
                conn.execute(
                    """
                    INSERT INTO public.mock_interview_sessions (
                        session_id, user_id, career_id, career_title, mode, status,
                        payload_json, created_at, completed_at
                    ) VALUES (%s, %s, %s, %s, %s, %s, %s::jsonb, %s, %s);
                    """,
                    (
                        new_iv_id,
                        user_id,
                        iv["career_id"],
                        iv["career_title"],
                        iv["mode"],
                        iv["status"],
                        json.dumps(iv_payload),
                        iv["created_at"],
                        iv.get("completed_at") or None,
                    ),
                )
            if interviews:
                imported_counts["mock_interview_sessions"] = len(interviews)

            resumes = workspace_bundle.get("resume_analyses", [])
            for ra in resumes:
                new_ra_id = str(uuid.uuid4())
                ra_payload = dict(ra["payload"])
                ra_payload["analysis_id"] = new_ra_id
                ra_payload["client_id"] = user_id
                conn.execute(
                    """
                    INSERT INTO public.resume_analyses (
                        analysis_id, user_id, career_id, career_title, source_type,
                        payload_json, created_at
                    ) VALUES (%s, %s, %s, %s, %s, %s::jsonb, %s);
                    """,
                    (
                        new_ra_id,
                        user_id,
                        ra["career_id"],
                        ra["career_title"],
                        ra["source_type"],
                        json.dumps(ra_payload),
                        ra["created_at"],
                    ),
                )
            if resumes:
                imported_counts["resume_analyses"] = len(resumes)

            conn.execute(
                """
                INSERT INTO public.workspace_imports (
                    user_id, source_client_id, imported_counts_json, imported_at
                ) VALUES (%s, %s, %s::jsonb, %s);
                """,
                (user_id, source_client_id, json.dumps(imported_counts), now),
            )
        return imported_counts

    def export_all_user_data(self, user_id: str) -> dict[str, Any]:
        """Export all sanitized records belonging strictly to user_id under PostgreSQL RLS."""
        prefs = self.get_preferences(user_id)
        out: dict[str, Any] = {
            "user_id": user_id,
            "exported_at": datetime.now(UTC).isoformat(),
            "account_preferences": {
                "display_name": prefs.display_name,
                "daily_learning_minutes": prefs.daily_learning_minutes,
                "weekly_digest_enabled": prefs.weekly_digest_enabled,
                "telemetry_opt_in": prefs.telemetry_opt_in,
            },
        }
        with self._user_tx(user_id) as conn:
            cp = conn.execute(
                "SELECT profile_json FROM public.student_career_profiles WHERE user_id = %s;",
                (user_id,),
            ).fetchone()
            out["career_profile"] = _coerce_json_field(cp["profile_json"]) if cp else None

            sp = conn.execute(
                "SELECT profile_json FROM public.student_skill_profiles WHERE user_id = %s;",
                (user_id,),
            ).fetchone()
            out["skill_profile"] = _coerce_json_field(sp["profile_json"]) if sp else None

            ar_rows = conn.execute(
                """
                SELECT summary_json FROM public.assessment_results
                WHERE user_id = %s ORDER BY created_at DESC;
                """,
                (user_id,),
            ).fetchall()
            out["assessment_results"] = [_coerce_json_field(r["summary_json"]) for r in ar_rows]

            sc_rows = conn.execute(
                """
                SELECT career_id, notes, saved_at FROM public.saved_careers
                WHERE user_id = %s ORDER BY saved_at DESC;
                """,
                (user_id,),
            ).fetchall()
            out["saved_careers"] = [
                {
                    "career_id": str(r["career_id"]),
                    "notes": str(r["notes"]),
                    "saved_at": _coerce_iso_ts(r["saved_at"]),
                }
                for r in sc_rows
            ]

            rec_rows = conn.execute(
                """
                SELECT payload_json FROM public.recommendation_snapshots
                WHERE user_id = %s ORDER BY created_at DESC;
                """,
                (user_id,),
            ).fetchall()
            out["recommendation_snapshots"] = [
                _coerce_json_field(r["payload_json"]) for r in rec_rows
            ]

            gap_rows = conn.execute(
                """
                SELECT payload_json FROM public.skill_gap_snapshots
                WHERE user_id = %s ORDER BY created_at DESC;
                """,
                (user_id,),
            ).fetchall()
            out["skill_gap_snapshots"] = [_coerce_json_field(r["payload_json"]) for r in gap_rows]

            rm = conn.execute(
                "SELECT payload_json FROM public.adaptive_learning_roadmaps WHERE user_id = %s;",
                (user_id,),
            ).fetchone()
            out["active_roadmap"] = _coerce_json_field(rm["payload_json"]) if rm else None

            tp_rows = conn.execute(
                """
                SELECT career_id, task_id, completed, completed_at, task_snapshot_json
                FROM public.roadmap_task_progress
                WHERE user_id = %s;
                """,
                (user_id,),
            ).fetchall()
            out["roadmap_task_progress"] = [
                {
                    "career_id": str(r["career_id"]),
                    "task_id": str(r["task_id"]),
                    "completed": bool(r["completed"]),
                    "completed_at": (
                        _coerce_iso_ts(r["completed_at"]) if r["completed_at"] else None
                    ),
                    "task_snapshot": _coerce_json_field(r["task_snapshot_json"]),
                }
                for r in tp_rows
            ]

            rh_rows = conn.execute(
                """
                SELECT career_id, career_title, version_number, trigger_source,
                       change_summary, reasons_json, created_at
                FROM public.roadmap_update_history
                WHERE user_id = %s ORDER BY id DESC;
                """,
                (user_id,),
            ).fetchall()
            out["roadmap_update_history"] = [
                {
                    "career_id": str(r["career_id"]),
                    "career_title": str(r["career_title"]),
                    "version_number": int(r["version_number"]),
                    "trigger_source": str(r["trigger_source"]),
                    "change_summary": str(r["change_summary"]),
                    "reasons": _coerce_json_field(r["reasons_json"]),
                    "created_at": _coerce_iso_ts(r["created_at"]),
                }
                for r in rh_rows
            ]

            iv_rows = conn.execute(
                """
                SELECT payload_json FROM public.mock_interview_sessions
                WHERE user_id = %s ORDER BY created_at DESC;
                """,
                (user_id,),
            ).fetchall()
            out["mock_interviews"] = [_coerce_json_field(r["payload_json"]) for r in iv_rows]

            ra_rows = conn.execute(
                """
                SELECT payload_json FROM public.resume_analyses
                WHERE user_id = %s ORDER BY created_at DESC;
                """,
                (user_id,),
            ).fetchall()
            out["resume_analyses"] = [_coerce_json_field(r["payload_json"]) for r in ra_rows]

            conv_rows = conn.execute(
                """
                SELECT conversation_id, title, created_at, updated_at
                FROM public.mentor_conversations
                WHERE user_id = %s ORDER BY updated_at DESC;
                """,
                (user_id,),
            ).fetchall()
            mentor_export: list[dict[str, Any]] = []
            for conv in conv_rows:
                cid = str(conv["conversation_id"])
                msgs = conn.execute(
                    """
                    SELECT message_id, role, content, ai_mode, mode_label,
                           cited_evidence_json, limitations, fallback_used, created_at
                    FROM public.mentor_messages
                    WHERE user_id = %s AND conversation_id = %s
                    ORDER BY created_at ASC;
                    """,
                    (user_id, cid),
                ).fetchall()
                mentor_export.append(
                    {
                        "conversation_id": cid,
                        "title": str(conv["title"]),
                        "created_at": _coerce_iso_ts(conv["created_at"]),
                        "updated_at": _coerce_iso_ts(conv["updated_at"]),
                        "messages": [
                            {
                                "message_id": str(m["message_id"]),
                                "role": str(m["role"]),
                                "content": str(m["content"]),
                                "ai_mode": str(m["ai_mode"]),
                                "mode_label": str(m["mode_label"]),
                                "cited_evidence_ids": _coerce_json_field(
                                    m["cited_evidence_json"]
                                ),
                                "limitations": str(m["limitations"]),
                                "fallback_used": bool(m["fallback_used"]),
                                "created_at": _coerce_iso_ts(m["created_at"]),
                            }
                            for m in msgs
                        ],
                    }
                )
            out["mentor_conversations"] = mentor_export
        return out

    def delete_all_user_data(self, user_id: str) -> dict[str, int]:
        """Atomically delete every user-owned PostgreSQL record inside one RLS transaction."""
        deleted_counts: dict[str, int] = {}
        # Strict child-to-parent order across all 18 user-owned PostgreSQL tables
        tables_in_delete_order = (
            "mentor_messages",
            "mentor_conversations",
            "ai_usage_logs",
            "assessment_answers",
            "assessment_results",
            "assessment_sessions",
            "resume_analyses",
            "mock_interview_sessions",
            "roadmap_update_history",
            "roadmap_task_progress",
            "adaptive_learning_roadmaps",
            "skill_gap_snapshots",
            "saved_careers",
            "recommendation_snapshots",
            "student_skill_profiles",
            "student_career_profiles",
            "workspace_imports",
            "user_account_preferences",
        )
        with self._user_tx(user_id) as conn:
            for table in tables_in_delete_order:
                cur = conn.execute(
                    f"DELETE FROM public.{table} WHERE user_id = %s;",  # noqa: S608
                    (user_id,),
                )
                deleted_counts[table] = cur.rowcount
        return deleted_counts
