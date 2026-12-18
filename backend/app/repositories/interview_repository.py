"""SQLite repository for Phase 6 Mock Interview sessions, responses, and history."""

import json
import sqlite3
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Protocol, runtime_checkable


@dataclass
class InterviewSessionRecord:
    """Persisted mock interview session state."""

    session_id: str
    client_id: str
    career_id: str
    career_title: str
    mode: str
    status: str
    payload: dict[str, Any]
    created_at: str
    completed_at: str | None


@runtime_checkable
class InterviewRepositoryPort(Protocol):
    """Persistence contract decoupling mock interview business logic from SQLite/Supabase."""

    def initialize(self) -> None:
        """Create interview tables non-destructively."""
        ...

    def save_session(self, record: InterviewSessionRecord) -> None:
        """Insert or update a mock interview session scoped by client_id."""
        ...

    def get_session(self, session_id: str, client_id: str) -> InterviewSessionRecord | None:
        """Fetch an interview session owned by client_id."""
        ...

    def list_history(self, client_id: str, limit: int = 20) -> list[InterviewSessionRecord]:
        """List interview sessions for client_id newest first."""
        ...


class SQLiteInterviewRepository:
    """SQLite persistence adapter for Phase 6 Mock Interviews."""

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
                CREATE TABLE IF NOT EXISTS mock_interview_sessions (
                    session_id TEXT PRIMARY KEY,
                    client_id TEXT NOT NULL,
                    career_id TEXT NOT NULL,
                    career_title TEXT NOT NULL,
                    mode TEXT NOT NULL,
                    status TEXT NOT NULL,
                    payload_json TEXT NOT NULL,
                    created_at TEXT NOT NULL,
                    completed_at TEXT
                );
                CREATE INDEX IF NOT EXISTS idx_mock_interview_client_created
                    ON mock_interview_sessions(client_id, created_at DESC);
                """
            )

    def save_session(self, record: InterviewSessionRecord) -> None:
        with self._connect() as conn:
            conn.execute(
                """
                INSERT INTO mock_interview_sessions (
                    session_id, client_id, career_id, career_title, mode,
                    status, payload_json, created_at, completed_at
                )
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                ON CONFLICT(session_id) DO UPDATE SET
                    status = excluded.status,
                    payload_json = excluded.payload_json,
                    completed_at = excluded.completed_at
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
        with self._connect() as conn:
            row = conn.execute(
                """
                SELECT session_id, client_id, career_id, career_title, mode,
                       status, payload_json, created_at, completed_at
                FROM mock_interview_sessions
                WHERE session_id = ? AND client_id = ?
                """,
                (session_id, client_id),
            ).fetchone()
            if row is None:
                return None
            return InterviewSessionRecord(
                session_id=row["session_id"],
                client_id=row["client_id"],
                career_id=row["career_id"],
                career_title=row["career_title"],
                mode=row["mode"],
                status=row["status"],
                payload=json.loads(row["payload_json"]),
                created_at=row["created_at"],
                completed_at=row["completed_at"],
            )

    def list_history(self, client_id: str, limit: int = 20) -> list[InterviewSessionRecord]:
        with self._connect() as conn:
            rows = conn.execute(
                """
                SELECT session_id, client_id, career_id, career_title, mode,
                       status, payload_json, created_at, completed_at
                FROM mock_interview_sessions
                WHERE client_id = ?
                ORDER BY created_at DESC
                LIMIT ?
                """,
                (client_id, limit),
            ).fetchall()
            return [
                InterviewSessionRecord(
                    session_id=row["session_id"],
                    client_id=row["client_id"],
                    career_id=row["career_id"],
                    career_title=row["career_title"],
                    mode=row["mode"],
                    status=row["status"],
                    payload=json.loads(row["payload_json"]),
                    created_at=row["created_at"],
                    completed_at=row["completed_at"],
                )
                for row in rows
            ]
