"""Repository abstraction and SQLite implementation for local Phase 2 persistence.

Designed with clean domain contracts so Phase 3+ can swap in a Supabase PostgreSQL
repository without modifying assessment or adaptive engine business logic.
"""

import json
import sqlite3
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path
from typing import Any, Literal, Protocol, runtime_checkable

from app.data.question_models import DifficultyLevel
from app.services.adaptive_engine import RecordedAnswerRecord

SessionStatus = Literal["active", "completed"]


@dataclass
class AssessmentSessionRecord:
    """Persisted assessment session state."""

    id: str
    client_id: str
    session_token_hash: str
    assessment_id: str
    starting_level: DifficultyLevel
    status: SessionStatus
    current_difficulty: DifficultyLevel
    consecutive_correct: int
    consecutive_struggle: int
    total_questions: int
    delivered_question_ids: list[str]
    difficulty_history: list[dict[str, Any]]
    started_at: str
    completed_at: str | None = None


@dataclass
class CompletedResultSummary:
    """Persisted completed assessment summary row."""

    session_id: str
    client_id: str
    assessment_id: str
    overall_score: float
    raw_accuracy: float
    demonstrated_level: str
    evidence_sufficiency: str
    summary: dict[str, Any]
    created_at: str


class DuplicateAnswerConflictError(Exception):
    """Raised when an answer for the same session and question already exists."""


@runtime_checkable
class AssessmentRepositoryPort(Protocol):
    """Persistence contract for assessment sessions, answers, results, and skill profiles."""

    def initialize(self) -> None:
        """Ensure underlying schema exists."""
        ...

    def health_check(self) -> bool:
        """Check storage availability."""
        ...

    def create_session(self, session: AssessmentSessionRecord) -> None:
        """Persist a newly started assessment session."""
        ...

    def get_session(self, session_id: str) -> AssessmentSessionRecord | None:
        """Retrieve an assessment session by ID."""
        ...

    def update_session_progress(
        self,
        *,
        session_id: str,
        current_difficulty: DifficultyLevel,
        consecutive_correct: int,
        consecutive_struggle: int,
        delivered_question_ids: list[str],
        difficulty_history: list[dict[str, Any]],
    ) -> None:
        """Persist adaptive state and delivered question history."""
        ...

    def record_answer(self, session_id: str, answer: RecordedAnswerRecord) -> None:
        """Persist an authoritative evaluated answer, rejecting duplicates."""
        ...

    def list_answers(self, session_id: str) -> list[RecordedAnswerRecord]:
        """List recorded answers for a session in submission order."""
        ...

    def save_completed_result(
        self,
        *,
        session_id: str,
        completed_at: str,
        result_row: CompletedResultSummary,
    ) -> None:
        """Mark session completed and store its authoritative evaluation result."""
        ...

    def get_result(self, session_id: str) -> CompletedResultSummary | None:
        """Fetch stored evaluation result for a completed session."""
        ...

    def list_client_results(self, client_id: str) -> list[CompletedResultSummary]:
        """List completed assessment results scoped to an anonymous client ID."""
        ...

    def upsert_skill_profile(self, client_id: str, profile: dict[str, Any]) -> None:
        """Store or update the structured skill profile for an anonymous client ID."""
        ...

    def get_skill_profile(self, client_id: str) -> dict[str, Any] | None:
        """Fetch structured skill profile for an anonymous client ID."""
        ...


class SQLiteAssessmentRepository:
    """SQLite-backed local development repository with strict parameterized queries."""

    def __init__(self, db_path: str) -> None:
        self.db_path = db_path
        if db_path != ":memory:":
            Path(db_path).parent.mkdir(parents=True, exist_ok=True)
        self.initialize()

    def _connect(self) -> sqlite3.Connection:
        conn = sqlite3.connect(self.db_path, timeout=10.0)
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA foreign_keys = ON;")
        if self.db_path != ":memory:":
            conn.execute("PRAGMA journal_mode = WAL;")
        return conn

    def initialize(self) -> None:
        with self._connect() as conn:
            conn.executescript(
                """
                CREATE TABLE IF NOT EXISTS assessment_sessions (
                    id TEXT PRIMARY KEY,
                    client_id TEXT NOT NULL,
                    session_token_hash TEXT NOT NULL,
                    assessment_id TEXT NOT NULL,
                    starting_level TEXT NOT NULL,
                    status TEXT NOT NULL,
                    current_difficulty TEXT NOT NULL,
                    consecutive_correct INTEGER NOT NULL DEFAULT 0,
                    consecutive_struggle INTEGER NOT NULL DEFAULT 0,
                    total_questions INTEGER NOT NULL,
                    delivered_question_ids_json TEXT NOT NULL,
                    difficulty_history_json TEXT NOT NULL,
                    started_at TEXT NOT NULL,
                    completed_at TEXT
                );

                CREATE INDEX IF NOT EXISTS idx_sessions_client_id
                    ON assessment_sessions(client_id);

                CREATE TABLE IF NOT EXISTS assessment_answers (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    session_id TEXT NOT NULL,
                    question_id TEXT NOT NULL,
                    category TEXT NOT NULL,
                    difficulty TEXT NOT NULL,
                    selected_index INTEGER,
                    skipped INTEGER NOT NULL,
                    is_correct INTEGER NOT NULL,
                    question_order INTEGER NOT NULL,
                    answered_at TEXT NOT NULL,
                    UNIQUE(session_id, question_id),
                    FOREIGN KEY(session_id) REFERENCES assessment_sessions(id) ON DELETE CASCADE
                );

                CREATE TABLE IF NOT EXISTS assessment_results (
                    session_id TEXT PRIMARY KEY,
                    client_id TEXT NOT NULL,
                    assessment_id TEXT NOT NULL,
                    overall_score REAL NOT NULL,
                    raw_accuracy REAL NOT NULL,
                    demonstrated_level TEXT NOT NULL,
                    evidence_sufficiency TEXT NOT NULL,
                    summary_json TEXT NOT NULL,
                    created_at TEXT NOT NULL,
                    FOREIGN KEY(session_id) REFERENCES assessment_sessions(id) ON DELETE CASCADE
                );

                CREATE INDEX IF NOT EXISTS idx_results_client_created
                    ON assessment_results(client_id, created_at DESC);

                CREATE TABLE IF NOT EXISTS student_skill_profiles (
                    client_id TEXT PRIMARY KEY,
                    overall_mastery REAL,
                    assessments_completed INTEGER NOT NULL DEFAULT 0,
                    profile_json TEXT NOT NULL,
                    updated_at TEXT NOT NULL
                );
                """
            )

    def health_check(self) -> bool:
        try:
            with self._connect() as conn:
                conn.execute("SELECT 1;").fetchone()
            return True
        except sqlite3.Error:
            return False

    def create_session(self, session: AssessmentSessionRecord) -> None:
        with self._connect() as conn:
            conn.execute(
                """
                INSERT INTO assessment_sessions (
                    id, client_id, session_token_hash, assessment_id, starting_level,
                    status, current_difficulty, consecutive_correct, consecutive_struggle,
                    total_questions, delivered_question_ids_json, difficulty_history_json,
                    started_at, completed_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?);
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
        with self._connect() as conn:
            row = conn.execute(
                "SELECT * FROM assessment_sessions WHERE id = ?;",
                (session_id,),
            ).fetchone()
        if row is None:
            return None
        return AssessmentSessionRecord(
            id=str(row["id"]),
            client_id=str(row["client_id"]),
            session_token_hash=str(row["session_token_hash"]),
            assessment_id=str(row["assessment_id"]),
            starting_level=row["starting_level"],
            status=row["status"],
            current_difficulty=row["current_difficulty"],
            consecutive_correct=int(row["consecutive_correct"]),
            consecutive_struggle=int(row["consecutive_struggle"]),
            total_questions=int(row["total_questions"]),
            delivered_question_ids=list(json.loads(row["delivered_question_ids_json"])),
            difficulty_history=list(json.loads(row["difficulty_history_json"])),
            started_at=str(row["started_at"]),
            completed_at=row["completed_at"],
        )

    def update_session_progress(
        self,
        *,
        session_id: str,
        current_difficulty: DifficultyLevel,
        consecutive_correct: int,
        consecutive_struggle: int,
        delivered_question_ids: list[str],
        difficulty_history: list[dict[str, Any]],
    ) -> None:
        with self._connect() as conn:
            conn.execute(
                """
                UPDATE assessment_sessions
                SET current_difficulty = ?,
                    consecutive_correct = ?,
                    consecutive_struggle = ?,
                    delivered_question_ids_json = ?,
                    difficulty_history_json = ?
                WHERE id = ?;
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
            with self._connect() as conn:
                conn.execute(
                    """
                    INSERT INTO assessment_answers (
                        session_id, question_id, category, difficulty,
                        selected_index, skipped, is_correct, question_order, answered_at
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?);
                    """,
                    (
                        session_id,
                        answer.question_id,
                        answer.category,
                        answer.difficulty,
                        answer.selected_index,
                        1 if answer.skipped else 0,
                        1 if answer.is_correct else 0,
                        answer.question_order,
                        now,
                    ),
                )
        except sqlite3.IntegrityError as exc:
            raise DuplicateAnswerConflictError(
                f"Answer already recorded for question '{answer.question_id}'."
            ) from exc

    def list_answers(self, session_id: str) -> list[RecordedAnswerRecord]:
        with self._connect() as conn:
            rows = conn.execute(
                """
                SELECT question_id, category, difficulty, selected_index,
                       skipped, is_correct, question_order
                FROM assessment_answers
                WHERE session_id = ?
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
        with self._connect() as conn:
            conn.execute(
                """
                UPDATE assessment_sessions
                SET status = 'completed', completed_at = ?
                WHERE id = ?;
                """,
                (completed_at, session_id),
            )
            conn.execute(
                """
                INSERT OR REPLACE INTO assessment_results (
                    session_id, client_id, assessment_id, overall_score, raw_accuracy,
                    demonstrated_level, evidence_sufficiency, summary_json, created_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?);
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
        with self._connect() as conn:
            row = conn.execute(
                "SELECT * FROM assessment_results WHERE session_id = ?;",
                (session_id,),
            ).fetchone()
        if row is None:
            return None
        return self._row_to_result(row)

    def list_client_results(self, client_id: str) -> list[CompletedResultSummary]:
        with self._connect() as conn:
            rows = conn.execute(
                """
                SELECT * FROM assessment_results
                WHERE client_id = ?
                ORDER BY created_at DESC;
                """,
                (client_id,),
            ).fetchall()
        return [self._row_to_result(row) for row in rows]

    def upsert_skill_profile(self, client_id: str, profile: dict[str, Any]) -> None:
        now = datetime.now(UTC).isoformat()
        with self._connect() as conn:
            conn.execute(
                """
                INSERT INTO student_skill_profiles (
                    client_id, overall_mastery, assessments_completed, profile_json, updated_at
                ) VALUES (?, ?, ?, ?, ?)
                ON CONFLICT(client_id) DO UPDATE SET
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
        with self._connect() as conn:
            row = conn.execute(
                "SELECT profile_json FROM student_skill_profiles WHERE client_id = ?;",
                (client_id,),
            ).fetchone()
        if row is None:
            return None
        return dict(json.loads(row["profile_json"]))

    @staticmethod
    def _row_to_result(row: sqlite3.Row) -> CompletedResultSummary:
        return CompletedResultSummary(
            session_id=str(row["session_id"]),
            client_id=str(row["client_id"]),
            assessment_id=str(row["assessment_id"]),
            overall_score=float(row["overall_score"]),
            raw_accuracy=float(row["raw_accuracy"]),
            demonstrated_level=str(row["demonstrated_level"]),
            evidence_sufficiency=str(row["evidence_sufficiency"]),
            summary=dict(json.loads(row["summary_json"])),
            created_at=str(row["created_at"]),
        )
