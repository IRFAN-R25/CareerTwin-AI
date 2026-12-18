"""SQLite repository for Phase 3 student career profiles, snapshots, and saved careers."""

import json
import sqlite3
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path
from typing import Any, Protocol, runtime_checkable


@dataclass
class CareerProfileRecord:
    """Persisted student onboarding and career preference record."""

    client_id: str
    profile: dict[str, Any]
    updated_at: str


@dataclass
class RecommendationSnapshotRecord:
    """Persisted recommendation run snapshot."""

    snapshot_id: str
    client_id: str
    trigger_source: str
    top_career_id: str
    top_career_title: str
    top_score: float
    explanation_engine: str
    payload: dict[str, Any]
    created_at: str


@dataclass
class SavedCareerRecord:
    """Persisted saved career preference."""

    client_id: str
    career_id: str
    notes: str
    saved_at: str


@runtime_checkable
class CareerRepositoryPort(Protocol):
    """Persistence contract for profiles, recommendations, history, and saved careers."""

    def initialize(self) -> None:
        """Create tables safely without altering Phase 2 assessment tables."""
        ...

    def upsert_career_profile(self, client_id: str, profile: dict[str, Any]) -> CareerProfileRecord:
        """Save or update a student career profile."""
        ...

    def get_career_profile(self, client_id: str) -> CareerProfileRecord | None:
        """Fetch a student career profile by client_id."""
        ...

    def save_recommendation_snapshot(self, snapshot: RecommendationSnapshotRecord) -> None:
        """Persist a calculated recommendation run."""
        ...

    def get_latest_snapshot(self, client_id: str) -> RecommendationSnapshotRecord | None:
        """Return the latest recommendation snapshot for client_id."""
        ...

    def list_recommendation_history(
        self, client_id: str, limit: int = 20
    ) -> list[RecommendationSnapshotRecord]:
        """Return recommendation snapshot history ordered newest first."""
        ...

    def save_career(self, client_id: str, career_id: str, notes: str = "") -> SavedCareerRecord:
        """Bookmark a preferred career."""
        ...

    def remove_saved_career(self, client_id: str, career_id: str) -> bool:
        """Remove a saved career preference."""
        ...

    def list_saved_careers(self, client_id: str) -> list[SavedCareerRecord]:
        """List saved careers for client_id."""
        ...


class SQLiteCareerRepository:
    """SQLite-backed career profile and recommendation persistence using safe migrations."""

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
                CREATE TABLE IF NOT EXISTS student_career_profiles (
                    client_id TEXT PRIMARY KEY,
                    profile_json TEXT NOT NULL,
                    updated_at TEXT NOT NULL
                );

                CREATE TABLE IF NOT EXISTS recommendation_snapshots (
                    snapshot_id TEXT PRIMARY KEY,
                    client_id TEXT NOT NULL,
                    trigger_source TEXT NOT NULL,
                    top_career_id TEXT NOT NULL,
                    top_career_title TEXT NOT NULL,
                    top_score REAL NOT NULL,
                    explanation_engine TEXT NOT NULL,
                    payload_json TEXT NOT NULL,
                    created_at TEXT NOT NULL
                );

                CREATE INDEX IF NOT EXISTS idx_rec_snapshots_client_created
                    ON recommendation_snapshots(client_id, created_at DESC);

                CREATE TABLE IF NOT EXISTS saved_careers (
                    client_id TEXT NOT NULL,
                    career_id TEXT NOT NULL,
                    notes TEXT NOT NULL DEFAULT '',
                    saved_at TEXT NOT NULL,
                    PRIMARY KEY (client_id, career_id)
                );
                """
            )

    def upsert_career_profile(self, client_id: str, profile: dict[str, Any]) -> CareerProfileRecord:
        now = datetime.now(UTC).isoformat()
        with self._connect() as conn:
            conn.execute(
                """
                INSERT INTO student_career_profiles (client_id, profile_json, updated_at)
                VALUES (?, ?, ?)
                ON CONFLICT(client_id) DO UPDATE SET
                    profile_json = excluded.profile_json,
                    updated_at = excluded.updated_at;
                """,
                (client_id, json.dumps(profile), now),
            )
        return CareerProfileRecord(client_id=client_id, profile=profile, updated_at=now)

    def get_career_profile(self, client_id: str) -> CareerProfileRecord | None:
        with self._connect() as conn:
            row = conn.execute(
                "SELECT * FROM student_career_profiles WHERE client_id = ?;",
                (client_id,),
            ).fetchone()
        if row is None:
            return None
        return CareerProfileRecord(
            client_id=str(row["client_id"]),
            profile=dict(json.loads(row["profile_json"])),
            updated_at=str(row["updated_at"]),
        )

    def save_recommendation_snapshot(self, snapshot: RecommendationSnapshotRecord) -> None:
        with self._connect() as conn:
            conn.execute(
                """
                INSERT INTO recommendation_snapshots (
                    snapshot_id, client_id, trigger_source, top_career_id,
                    top_career_title, top_score, explanation_engine, payload_json, created_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?);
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
        with self._connect() as conn:
            row = conn.execute(
                """
                SELECT * FROM recommendation_snapshots
                WHERE client_id = ?
                ORDER BY created_at DESC
                LIMIT 1;
                """,
                (client_id,),
            ).fetchone()
        return self._row_to_snapshot(row) if row is not None else None

    def list_recommendation_history(
        self, client_id: str, limit: int = 20
    ) -> list[RecommendationSnapshotRecord]:
        with self._connect() as conn:
            rows = conn.execute(
                """
                SELECT * FROM recommendation_snapshots
                WHERE client_id = ?
                ORDER BY created_at DESC
                LIMIT ?;
                """,
                (client_id, limit),
            ).fetchall()
        return [self._row_to_snapshot(r) for r in rows]

    def save_career(self, client_id: str, career_id: str, notes: str = "") -> SavedCareerRecord:
        now = datetime.now(UTC).isoformat()
        with self._connect() as conn:
            conn.execute(
                """
                INSERT INTO saved_careers (client_id, career_id, notes, saved_at)
                VALUES (?, ?, ?, ?)
                ON CONFLICT(client_id, career_id) DO UPDATE SET
                    notes = excluded.notes,
                    saved_at = excluded.saved_at;
                """,
                (client_id, career_id, notes, now),
            )
        return SavedCareerRecord(
            client_id=client_id,
            career_id=career_id,
            notes=notes,
            saved_at=now,
        )

    def remove_saved_career(self, client_id: str, career_id: str) -> bool:
        with self._connect() as conn:
            cursor = conn.execute(
                "DELETE FROM saved_careers WHERE client_id = ? AND career_id = ?;",
                (client_id, career_id),
            )
        return cursor.rowcount > 0

    def list_saved_careers(self, client_id: str) -> list[SavedCareerRecord]:
        with self._connect() as conn:
            rows = conn.execute(
                """
                SELECT * FROM saved_careers
                WHERE client_id = ?
                ORDER BY saved_at DESC;
                """,
                (client_id,),
            ).fetchall()
        return [
            SavedCareerRecord(
                client_id=str(row["client_id"]),
                career_id=str(row["career_id"]),
                notes=str(row["notes"]),
                saved_at=str(row["saved_at"]),
            )
            for row in rows
        ]

    @staticmethod
    def _row_to_snapshot(row: sqlite3.Row) -> RecommendationSnapshotRecord:
        return RecommendationSnapshotRecord(
            snapshot_id=str(row["snapshot_id"]),
            client_id=str(row["client_id"]),
            trigger_source=str(row["trigger_source"]),
            top_career_id=str(row["top_career_id"]),
            top_career_title=str(row["top_career_title"]),
            top_score=float(row["top_score"]),
            explanation_engine=str(row["explanation_engine"]),
            payload=dict(json.loads(row["payload_json"])),
            created_at=str(row["created_at"]),
        )
