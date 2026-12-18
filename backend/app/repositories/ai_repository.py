"""SQLite persistence for Phase 8 AI usage logs and Career Mentor conversations."""

import json
import sqlite3
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path
from typing import Any, Protocol, runtime_checkable


@dataclass
class AIUsageLogEntry:
    """Single non-PII AI usage audit record."""

    user_id: str
    feature: str
    provider: str
    model: str
    status: str
    input_tokens: int | None
    output_tokens: int | None
    latency_ms: int
    fallback_used: bool
    estimated_cost_usd: float | None
    created_at: str


@dataclass
class MentorConversationRecord:
    """Persisted Career Mentor conversation thread metadata."""

    conversation_id: str
    user_id: str
    title: str
    created_at: str
    updated_at: str


@dataclass
class MentorMessageRecord:
    """Single message within a Career Mentor conversation."""

    message_id: str
    conversation_id: str
    user_id: str
    role: str
    content: str
    ai_mode: str
    mode_label: str
    cited_evidence_ids: list[str]
    limitations: str
    fallback_used: bool
    created_at: str


@runtime_checkable
class AIRepositoryPort(Protocol):
    """Persistence contract decoupling AI logs and Mentor chat from SQLite/Postgres."""

    def initialize(self) -> None: ...
    def log_usage(self, entry: AIUsageLogEntry) -> None: ...
    def count_daily_usage(self, user_id: str, utc_day_prefix: str) -> int: ...
    def get_usage_summary(self, user_id: str, utc_day_prefix: str) -> dict[str, Any]: ...
    def create_conversation(self, conv: MentorConversationRecord) -> None: ...
    def get_conversation(
        self, conversation_id: str, user_id: str
    ) -> MentorConversationRecord | None: ...
    def list_conversations(
        self, user_id: str, limit: int = 20
    ) -> list[MentorConversationRecord]: ...
    def delete_conversation(self, conversation_id: str, user_id: str) -> bool: ...
    def add_message(self, msg: MentorMessageRecord) -> None: ...
    def list_messages(self, conversation_id: str, user_id: str) -> list[MentorMessageRecord]: ...


class SQLiteAIRepository:
    """SQLite persistence adapter for Phase 8 AI usage telemetry & Mentor conversations."""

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
                CREATE TABLE IF NOT EXISTS ai_usage_logs (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    user_id TEXT NOT NULL,
                    feature TEXT NOT NULL,
                    provider TEXT NOT NULL,
                    model TEXT NOT NULL DEFAULT '',
                    status TEXT NOT NULL,
                    input_tokens INTEGER,
                    output_tokens INTEGER,
                    latency_ms INTEGER NOT NULL DEFAULT 0,
                    fallback_used INTEGER NOT NULL DEFAULT 0,
                    estimated_cost_usd REAL,
                    created_at TEXT NOT NULL
                );
                CREATE INDEX IF NOT EXISTS idx_ai_usage_user_created
                    ON ai_usage_logs(user_id, created_at DESC);

                CREATE TABLE IF NOT EXISTS mentor_conversations (
                    conversation_id TEXT PRIMARY KEY,
                    user_id TEXT NOT NULL,
                    title TEXT NOT NULL,
                    created_at TEXT NOT NULL,
                    updated_at TEXT NOT NULL
                );
                CREATE INDEX IF NOT EXISTS idx_mentor_conv_user_updated
                    ON mentor_conversations(user_id, updated_at DESC);

                CREATE TABLE IF NOT EXISTS mentor_messages (
                    message_id TEXT PRIMARY KEY,
                    conversation_id TEXT NOT NULL,
                    user_id TEXT NOT NULL,
                    role TEXT NOT NULL,
                    content TEXT NOT NULL,
                    ai_mode TEXT NOT NULL DEFAULT 'rule_based',
                    mode_label TEXT NOT NULL DEFAULT '',
                    cited_evidence_json TEXT NOT NULL DEFAULT '[]',
                    limitations TEXT NOT NULL DEFAULT '',
                    fallback_used INTEGER NOT NULL DEFAULT 0,
                    created_at TEXT NOT NULL,
                    FOREIGN KEY(conversation_id) REFERENCES mentor_conversations(conversation_id)
                        ON DELETE CASCADE
                );
                CREATE INDEX IF NOT EXISTS idx_mentor_msg_conv
                    ON mentor_messages(user_id, conversation_id, created_at ASC);
                """
            )

    def log_usage(self, entry: AIUsageLogEntry) -> None:
        with self._connect() as conn:
            conn.execute(
                """
                INSERT INTO ai_usage_logs (
                    user_id, feature, provider, model, status, input_tokens,
                    output_tokens, latency_ms, fallback_used, estimated_cost_usd, created_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?);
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
                    1 if entry.fallback_used else 0,
                    entry.estimated_cost_usd,
                    entry.created_at,
                ),
            )

    def count_daily_usage(self, user_id: str, utc_day_prefix: str) -> int:
        with self._connect() as conn:
            row = conn.execute(
                """
                SELECT COUNT(*) AS cnt FROM ai_usage_logs
                WHERE user_id = ? AND created_at LIKE ? AND status IN ('success', 'simulated');
                """,
                (user_id, f"{utc_day_prefix}%"),
            ).fetchone()
            return int(row["cnt"]) if row else 0

    def get_usage_summary(self, user_id: str, utc_day_prefix: str) -> dict[str, Any]:
        with self._connect() as conn:
            rows = conn.execute(
                """
                SELECT feature, provider, status, input_tokens, output_tokens,
                       fallback_used, estimated_cost_usd, created_at
                FROM ai_usage_logs
                WHERE user_id = ?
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
        with self._connect() as conn:
            conn.execute(
                """
                INSERT INTO mentor_conversations (
                    conversation_id, user_id, title, created_at, updated_at
                ) VALUES (?, ?, ?, ?, ?);
                """,
                (conv.conversation_id, conv.user_id, conv.title, conv.created_at, conv.updated_at),
            )

    def get_conversation(
        self, conversation_id: str, user_id: str
    ) -> MentorConversationRecord | None:
        with self._connect() as conn:
            row = conn.execute(
                """
                SELECT * FROM mentor_conversations
                WHERE conversation_id = ? AND user_id = ?;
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
        with self._connect() as conn:
            rows = conn.execute(
                """
                SELECT * FROM mentor_conversations
                WHERE user_id = ?
                ORDER BY updated_at DESC LIMIT ?;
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
        with self._connect() as conn:
            cur = conn.execute(
                "DELETE FROM mentor_conversations WHERE conversation_id = ? AND user_id = ?;",
                (conversation_id, user_id),
            )
            return cur.rowcount > 0

    def add_message(self, msg: MentorMessageRecord) -> None:
        now = datetime.now(UTC).isoformat()
        with self._connect() as conn:
            conn.execute(
                """
                INSERT INTO mentor_messages (
                    message_id, conversation_id, user_id, role, content,
                    ai_mode, mode_label, cited_evidence_json, limitations,
                    fallback_used, created_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?);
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
                    1 if msg.fallback_used else 0,
                    msg.created_at,
                ),
            )
            conn.execute(
                """
                UPDATE mentor_conversations SET updated_at = ?
                WHERE conversation_id = ? AND user_id = ?;
                """,
                (now, msg.conversation_id, msg.user_id),
            )

    def list_messages(self, conversation_id: str, user_id: str) -> list[MentorMessageRecord]:
        with self._connect() as conn:
            rows = conn.execute(
                """
                SELECT * FROM mentor_messages
                WHERE conversation_id = ? AND user_id = ?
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
                    cited_evidence_ids=list(json.loads(r["cited_evidence_json"])),
                    limitations=str(r["limitations"]),
                    fallback_used=bool(r["fallback_used"]),
                    created_at=str(r["created_at"]),
                )
                for r in rows
            ]
