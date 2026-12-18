"""SQLite repository for Phase 4 Skill Gap Analysis snapshots (non-destructive)."""

import json
import sqlite3
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Protocol, runtime_checkable


@dataclass
class SkillGapSnapshotRecord:
    """Persisted career-specific skill gap snapshot."""

    snapshot_id: str
    client_id: str
    career_id: str
    career_title: str
    trigger_source: str
    career_preparation_progress: float
    assessment_evidence_coverage: float
    verified_gaps_count: int
    explanation_engine: str
    payload: dict[str, Any]
    created_at: str


@runtime_checkable
class SkillGapRepositoryPort(Protocol):
    """Persistence contract isolating skill gap business logic from storage engine."""

    def initialize(self) -> None:
        """Ensure skill_gap_snapshots table exists without touching Phase 2/3 tables."""
        ...

    def save_snapshot(self, snapshot: SkillGapSnapshotRecord) -> None:
        """Persist a skill gap calculation snapshot."""
        ...

    def get_latest_snapshot(
        self, client_id: str, career_id: str
    ) -> SkillGapSnapshotRecord | None:
        """Fetch latest gap snapshot for a specific client and career."""
        ...

    def get_latest_any_career_snapshot(
        self, client_id: str
    ) -> SkillGapSnapshotRecord | None:
        """Fetch the most recent gap snapshot across any career for a client."""
        ...

    def list_history(
        self, client_id: str, career_id: str | None = None, limit: int = 25
    ) -> list[SkillGapSnapshotRecord]:
        """List skill gap analysis history newest first."""
        ...


class SQLiteSkillGapRepository:
    """SQLite persistence implementation for Phase 4 skill gap snapshots."""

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
                CREATE TABLE IF NOT EXISTS skill_gap_snapshots (
                    snapshot_id TEXT PRIMARY KEY,
                    client_id TEXT NOT NULL,
                    career_id TEXT NOT NULL,
                    career_title TEXT NOT NULL,
                    trigger_source TEXT NOT NULL,
                    career_preparation_progress REAL NOT NULL,
                    assessment_evidence_coverage REAL NOT NULL,
                    verified_gaps_count INTEGER NOT NULL DEFAULT 0,
                    explanation_engine TEXT NOT NULL,
                    payload_json TEXT NOT NULL,
                    created_at TEXT NOT NULL
                );

                CREATE INDEX IF NOT EXISTS idx_gap_snapshots_client_career
                    ON skill_gap_snapshots(client_id, career_id, created_at DESC);

                CREATE INDEX IF NOT EXISTS idx_gap_snapshots_client_created
                    ON skill_gap_snapshots(client_id, created_at DESC);
                """
            )

    def save_snapshot(self, snapshot: SkillGapSnapshotRecord) -> None:
        with self._connect() as conn:
            conn.execute(
                """
                INSERT INTO skill_gap_snapshots (
                    snapshot_id, client_id, career_id, career_title, trigger_source,
                    career_preparation_progress, assessment_evidence_coverage,
                    verified_gaps_count, explanation_engine, payload_json, created_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?);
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
        with self._connect() as conn:
            row = conn.execute(
                """
                SELECT * FROM skill_gap_snapshots
                WHERE client_id = ? AND career_id = ?
                ORDER BY created_at DESC
                LIMIT 1;
                """,
                (client_id, career_id),
            ).fetchone()
        return self._row_to_record(row) if row is not None else None

    def get_latest_any_career_snapshot(
        self, client_id: str
    ) -> SkillGapSnapshotRecord | None:
        with self._connect() as conn:
            row = conn.execute(
                """
                SELECT * FROM skill_gap_snapshots
                WHERE client_id = ?
                ORDER BY created_at DESC
                LIMIT 1;
                """,
                (client_id,),
            ).fetchone()
        return self._row_to_record(row) if row is not None else None

    def list_history(
        self, client_id: str, career_id: str | None = None, limit: int = 25
    ) -> list[SkillGapSnapshotRecord]:
        with self._connect() as conn:
            if career_id:
                rows = conn.execute(
                    """
                    SELECT * FROM skill_gap_snapshots
                    WHERE client_id = ? AND career_id = ?
                    ORDER BY created_at DESC
                    LIMIT ?;
                    """,
                    (client_id, career_id, limit),
                ).fetchall()
            else:
                rows = conn.execute(
                    """
                    SELECT * FROM skill_gap_snapshots
                    WHERE client_id = ?
                    ORDER BY created_at DESC
                    LIMIT ?;
                    """,
                    (client_id, limit),
                ).fetchall()
        return [self._row_to_record(r) for r in rows]

    @staticmethod
    def _row_to_record(row: sqlite3.Row) -> SkillGapSnapshotRecord:
        return SkillGapSnapshotRecord(
            snapshot_id=str(row["snapshot_id"]),
            client_id=str(row["client_id"]),
            career_id=str(row["career_id"]),
            career_title=str(row["career_title"]),
            trigger_source=str(row["trigger_source"]),
            career_preparation_progress=float(row["career_preparation_progress"]),
            assessment_evidence_coverage=float(row["assessment_evidence_coverage"]),
            verified_gaps_count=int(row["verified_gaps_count"]),
            explanation_engine=str(row["explanation_engine"]),
            payload=dict(json.loads(row["payload_json"])),
            created_at=str(row["created_at"]),
        )
