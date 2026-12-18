"""SQLite repository storing sanitized Resume Analyzer results (no raw files or PII)."""

import json
import sqlite3
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Protocol, runtime_checkable


@dataclass
class ResumeAnalysisRecord:
    """Persisted non-PII resume keyword & section analysis summary."""

    analysis_id: str
    client_id: str
    career_id: str
    career_title: str
    source_type: str
    payload: dict[str, Any]
    created_at: str


@runtime_checkable
class ResumeRepositoryPort(Protocol):
    """Persistence contract decoupling resume analysis history from SQLite/Supabase."""

    def initialize(self) -> None:
        """Create resume_analyses table non-destructively."""
        ...

    def save_analysis(self, record: ResumeAnalysisRecord) -> None:
        """Persist sanitized resume analysis summary scoped to client_id."""
        ...

    def list_history(self, client_id: str, limit: int = 20) -> list[ResumeAnalysisRecord]:
        """List sanitized analysis history for client_id newest first."""
        ...


class SQLiteResumeRepository:
    """SQLite persistence adapter for Phase 6 Resume Analyzer summaries."""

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
                CREATE TABLE IF NOT EXISTS resume_analyses (
                    analysis_id TEXT PRIMARY KEY,
                    client_id TEXT NOT NULL,
                    career_id TEXT NOT NULL,
                    career_title TEXT NOT NULL,
                    source_type TEXT NOT NULL,
                    payload_json TEXT NOT NULL,
                    created_at TEXT NOT NULL
                );
                CREATE INDEX IF NOT EXISTS idx_resume_analyses_client_created
                    ON resume_analyses(client_id, created_at DESC);
                """
            )

    def save_analysis(self, record: ResumeAnalysisRecord) -> None:
        with self._connect() as conn:
            conn.execute(
                """
                INSERT INTO resume_analyses (
                    analysis_id, client_id, career_id, career_title,
                    source_type, payload_json, created_at
                )
                VALUES (?, ?, ?, ?, ?, ?, ?)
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
        with self._connect() as conn:
            rows = conn.execute(
                """
                SELECT analysis_id, client_id, career_id, career_title,
                       source_type, payload_json, created_at
                FROM resume_analyses
                WHERE client_id = ?
                ORDER BY created_at DESC
                LIMIT ?
                """,
                (client_id, limit),
            ).fetchall()
            return [
                ResumeAnalysisRecord(
                    analysis_id=row["analysis_id"],
                    client_id=row["client_id"],
                    career_id=row["career_id"],
                    career_title=row["career_title"],
                    source_type=row["source_type"],
                    payload=json.loads(row["payload_json"]),
                    created_at=row["created_at"],
                )
                for row in rows
            ]
