"""SQLite repository for Phase 5 Adaptive Learning Roadmaps & task progress."""

import json
import sqlite3
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path
from typing import Any, Protocol, runtime_checkable


@dataclass
class PersistedRoadmapRecord:
    """Active persisted roadmap for a client workspace."""

    client_id: str
    roadmap_id: str
    career_id: str
    version_number: int
    payload: dict[str, Any]
    updated_at: str


@dataclass
class RoadmapHistoryRecord:
    """Single roadmap adaptation log entry."""

    version_number: int
    career_id: str
    career_title: str
    trigger_source: str
    change_summary: str
    reasons: list[str]
    created_at: str


@runtime_checkable
class RoadmapRepositoryPort(Protocol):
    """Persistence contract decoupling roadmap domain logic from storage engine."""

    def initialize(self) -> None:
        """Create Phase 5 tables non-destructively."""
        ...

    def get_active_roadmap(self, client_id: str) -> PersistedRoadmapRecord | None:
        """Fetch active roadmap for client_id."""
        ...

    def save_active_roadmap(self, record: PersistedRoadmapRecord) -> None:
        """Persist active roadmap for client_id."""
        ...

    def get_completed_tasks(
        self, client_id: str, career_id: str
    ) -> dict[str, dict[str, Any]]:
        """Return task_id -> completion metadata map for a client and career."""
        ...

    def set_task_completion(
        self,
        *,
        client_id: str,
        career_id: str,
        task_id: str,
        completed: bool,
        task_snapshot: dict[str, Any],
    ) -> str | None:
        """Persist task completion toggle and return completed_at timestamp if completed."""
        ...

    def add_history_entry(self, client_id: str, entry: RoadmapHistoryRecord) -> None:
        """Append a roadmap adaptation history entry."""
        ...

    def list_history(
        self, client_id: str, limit: int = 20
    ) -> list[RoadmapHistoryRecord]:
        """List adaptation history newest first."""
        ...


class SQLiteRoadmapRepository:
    """SQLite persistence adapter for Phase 5 Adaptive Learning Roadmaps."""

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
                CREATE TABLE IF NOT EXISTS learning_roadmaps (
                    client_id TEXT PRIMARY KEY,
                    roadmap_id TEXT NOT NULL,
                    career_id TEXT NOT NULL,
                    version_number INTEGER NOT NULL DEFAULT 1,
                    payload_json TEXT NOT NULL,
                    updated_at TEXT NOT NULL
                );

                CREATE TABLE IF NOT EXISTS roadmap_task_progress (
                    client_id TEXT NOT NULL,
                    career_id TEXT NOT NULL,
                    task_id TEXT NOT NULL,
                    completed INTEGER NOT NULL DEFAULT 0,
                    completed_at TEXT,
                    task_snapshot_json TEXT NOT NULL,
                    PRIMARY KEY (client_id, career_id, task_id)
                );

                CREATE TABLE IF NOT EXISTS roadmap_update_history (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    client_id TEXT NOT NULL,
                    career_id TEXT NOT NULL,
                    career_title TEXT NOT NULL,
                    version_number INTEGER NOT NULL,
                    trigger_source TEXT NOT NULL,
                    change_summary TEXT NOT NULL,
                    reasons_json TEXT NOT NULL,
                    created_at TEXT NOT NULL
                );

                CREATE INDEX IF NOT EXISTS idx_roadmap_hist_client
                    ON roadmap_update_history(client_id, id DESC);
                """
            )

    def get_active_roadmap(self, client_id: str) -> PersistedRoadmapRecord | None:
        with self._connect() as conn:
            row = conn.execute(
                "SELECT * FROM learning_roadmaps WHERE client_id = ?;",
                (client_id,),
            ).fetchone()
        if row is None:
            return None
        return PersistedRoadmapRecord(
            client_id=str(row["client_id"]),
            roadmap_id=str(row["roadmap_id"]),
            career_id=str(row["career_id"]),
            version_number=int(row["version_number"]),
            payload=dict(json.loads(row["payload_json"])),
            updated_at=str(row["updated_at"]),
        )

    def save_active_roadmap(self, record: PersistedRoadmapRecord) -> None:
        with self._connect() as conn:
            conn.execute(
                """
                INSERT INTO learning_roadmaps (
                    client_id, roadmap_id, career_id, version_number, payload_json, updated_at
                ) VALUES (?, ?, ?, ?, ?, ?)
                ON CONFLICT(client_id) DO UPDATE SET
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
        with self._connect() as conn:
            rows = conn.execute(
                """
                SELECT task_id, completed, completed_at, task_snapshot_json
                FROM roadmap_task_progress
                WHERE client_id = ? AND career_id = ?;
                """,
                (client_id, career_id),
            ).fetchall()
        result: dict[str, dict[str, Any]] = {}
        for row in rows:
            result[str(row["task_id"])] = {
                "completed": bool(row["completed"]),
                "completed_at": row["completed_at"],
                "task_snapshot": dict(json.loads(row["task_snapshot_json"])),
            }
        return result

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
        with self._connect() as conn:
            conn.execute(
                """
                INSERT INTO roadmap_task_progress (
                    client_id, career_id, task_id, completed, completed_at, task_snapshot_json
                ) VALUES (?, ?, ?, ?, ?, ?)
                ON CONFLICT(client_id, career_id, task_id) DO UPDATE SET
                    completed = excluded.completed,
                    completed_at = excluded.completed_at,
                    task_snapshot_json = excluded.task_snapshot_json;
                """,
                (
                    client_id,
                    career_id,
                    task_id,
                    1 if completed else 0,
                    completed_at,
                    json.dumps(task_snapshot),
                ),
            )
        return completed_at

    def add_history_entry(self, client_id: str, entry: RoadmapHistoryRecord) -> None:
        with self._connect() as conn:
            conn.execute(
                """
                INSERT INTO roadmap_update_history (
                    client_id, career_id, career_title, version_number,
                    trigger_source, change_summary, reasons_json, created_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?);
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

    def list_history(
        self, client_id: str, limit: int = 20
    ) -> list[RoadmapHistoryRecord]:
        with self._connect() as conn:
            rows = conn.execute(
                """
                SELECT career_id, career_title, version_number, trigger_source,
                       change_summary, reasons_json, created_at
                FROM roadmap_update_history
                WHERE client_id = ?
                ORDER BY id DESC
                LIMIT ?;
                """,
                (client_id, limit),
            ).fetchall()
        return [
            RoadmapHistoryRecord(
                version_number=int(row["version_number"]),
                career_id=str(row["career_id"]),
                career_title=str(row["career_title"]),
                trigger_source=str(row["trigger_source"]),
                change_summary=str(row["change_summary"]),
                reasons=list(json.loads(row["reasons_json"])),
                created_at=str(row["created_at"]),
            )
            for row in rows
        ]
