"""SQLite persistence for isolated test auth users, account preferences, and workspace imports."""

import hashlib
import hmac
import json
import secrets
import sqlite3
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any, Protocol, runtime_checkable


@dataclass
class IsolatedTestUserRecord:
    """Local asymmetric-JWT sandbox user record (used only when Supabase is unconfigured)."""

    user_id: str
    email: str
    full_name: str
    password_hash: str
    email_verified: bool
    verification_token_hash: str | None
    reset_token_hash: str | None
    reset_expires_at: str | None
    created_at: str


@dataclass
class AccountPreferencesRecord:
    """User account profile & privacy settings."""

    user_id: str
    display_name: str
    daily_learning_minutes: int
    weekly_digest_enabled: bool
    telemetry_opt_in: bool
    updated_at: str


@runtime_checkable
class AuthAndAccountRepositoryPort(Protocol):
    """Repository port decoupling account preferences, export, import, and deletion."""

    def get_preferences(
        self,
        user_id: str,
        default_display_name: str = "",
    ) -> AccountPreferencesRecord: ...

    def upsert_preferences(
        self,
        *,
        user_id: str,
        display_name: str,
        daily_learning_minutes: int,
        weekly_digest_enabled: bool,
        telemetry_opt_in: bool,
    ) -> AccountPreferencesRecord: ...

    def has_workspace_import(self, user_id: str, source_client_id: str) -> bool: ...

    def import_verified_workspace(
        self,
        *,
        user_id: str,
        source_client_id: str,
        workspace_bundle: dict[str, Any],
    ) -> dict[str, int]: ...

    def export_all_user_data(self, user_id: str) -> dict[str, Any]: ...

    def delete_all_user_data(self, user_id: str) -> dict[str, int]: ...


def hash_secret(secret_value: str) -> str:
    """Hash passwords using random salt + scrypt (never plaintext)."""
    salt = secrets.token_hex(16)
    derived = hashlib.scrypt(
        secret_value.encode("utf-8"),
        salt=salt.encode("utf-8"),
        n=16384,
        r=8,
        p=1,
        dklen=32,
    ).hex()
    return f"scrypt${salt}${derived}"


def verify_secret(secret_value: str, stored_hash: str) -> bool:
    """Constant-time verification against scrypt password hash."""
    parts = stored_hash.split("$")
    if len(parts) != 3 or parts[0] != "scrypt":
        return False
    _, salt, expected_hex = parts
    derived = hashlib.scrypt(
        secret_value.encode("utf-8"),
        salt=salt.encode("utf-8"),
        n=16384,
        r=8,
        p=1,
        dklen=32,
    ).hex()
    return hmac.compare_digest(derived, expected_hex)


def hash_token_value(raw_token: str) -> str:
    return hashlib.sha256(raw_token.encode("utf-8")).hexdigest()


class SQLiteAuthAndAccountRepository:
    """Manages isolated test auth users, account preferences, imports, and full data deletion."""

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
                CREATE TABLE IF NOT EXISTS isolated_test_users (
                    user_id TEXT PRIMARY KEY,
                    email TEXT NOT NULL UNIQUE,
                    full_name TEXT NOT NULL,
                    password_hash TEXT NOT NULL,
                    email_verified INTEGER NOT NULL DEFAULT 0,
                    verification_token_hash TEXT,
                    reset_token_hash TEXT,
                    reset_expires_at TEXT,
                    created_at TEXT NOT NULL
                );

                CREATE TABLE IF NOT EXISTS user_account_preferences (
                    user_id TEXT PRIMARY KEY,
                    display_name TEXT NOT NULL DEFAULT '',
                    daily_learning_minutes INTEGER NOT NULL DEFAULT 60,
                    weekly_digest_enabled INTEGER NOT NULL DEFAULT 1,
                    telemetry_opt_in INTEGER NOT NULL DEFAULT 0,
                    updated_at TEXT NOT NULL
                );

                CREATE TABLE IF NOT EXISTS workspace_imports (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    user_id TEXT NOT NULL,
                    source_client_id TEXT NOT NULL,
                    imported_counts_json TEXT NOT NULL,
                    imported_at TEXT NOT NULL,
                    UNIQUE(user_id, source_client_id)
                );
                """
            )

    def create_test_user(
        self,
        *,
        user_id: str,
        email: str,
        full_name: str,
        password: str,
    ) -> tuple[IsolatedTestUserRecord, str]:
        normalized_email = email.strip().lower()
        verification_token = secrets.token_urlsafe(24)
        now = datetime.now(UTC).isoformat()
        with self._connect() as conn:
            existing = conn.execute(
                "SELECT 1 FROM isolated_test_users WHERE email = ?;",
                (normalized_email,),
            ).fetchone()
            if existing is not None:
                raise ValueError("EMAIL_ALREADY_REGISTERED")

            pw_hash = hash_secret(password)
            ver_hash = hash_token_value(verification_token)
            conn.execute(
                """
                INSERT INTO isolated_test_users (
                    user_id, email, full_name, password_hash, email_verified,
                    verification_token_hash, created_at
                ) VALUES (?, ?, ?, ?, 0, ?, ?);
                """,
                (user_id, normalized_email, full_name.strip(), pw_hash, ver_hash, now),
            )
            conn.execute(
                """
                INSERT INTO user_account_preferences (
                    user_id, display_name, daily_learning_minutes,
                    weekly_digest_enabled, telemetry_opt_in, updated_at
                ) VALUES (?, ?, 60, 1, 0, ?)
                ON CONFLICT(user_id) DO NOTHING;
                """,
                (user_id, full_name.strip(), now),
            )
        return (
            IsolatedTestUserRecord(
                user_id=user_id,
                email=normalized_email,
                full_name=full_name.strip(),
                password_hash=pw_hash,
                email_verified=False,
                verification_token_hash=ver_hash,
                reset_token_hash=None,
                reset_expires_at=None,
                created_at=now,
            ),
            verification_token,
        )

    def get_test_user_by_email(self, email: str) -> IsolatedTestUserRecord | None:
        normalized_email = email.strip().lower()
        with self._connect() as conn:
            row = conn.execute(
                "SELECT * FROM isolated_test_users WHERE email = ?;",
                (normalized_email,),
            ).fetchone()
            if row is None:
                return None
            return IsolatedTestUserRecord(
                user_id=str(row["user_id"]),
                email=str(row["email"]),
                full_name=str(row["full_name"]),
                password_hash=str(row["password_hash"]),
                email_verified=bool(row["email_verified"]),
                verification_token_hash=row["verification_token_hash"],
                reset_token_hash=row["reset_token_hash"],
                reset_expires_at=row["reset_expires_at"],
                created_at=str(row["created_at"]),
            )

    def verify_test_user_email(self, *, email: str, token: str) -> bool:
        user = self.get_test_user_by_email(email)
        if user is None or not user.verification_token_hash:
            return False
        if not hmac.compare_digest(hash_token_value(token), user.verification_token_hash):
            return False
        with self._connect() as conn:
            conn.execute(
                """
                UPDATE isolated_test_users
                SET email_verified = 1, verification_token_hash = NULL
                WHERE user_id = ?;
                """,
                (user.user_id,),
            )
        return True

    def create_password_reset_token(self, email: str) -> str | None:
        user = self.get_test_user_by_email(email)
        if user is None:
            return None
        reset_token = secrets.token_urlsafe(24)
        expires_at = (datetime.now(UTC) + timedelta(minutes=30)).isoformat()
        with self._connect() as conn:
            conn.execute(
                """
                UPDATE isolated_test_users
                SET reset_token_hash = ?, reset_expires_at = ?
                WHERE user_id = ?;
                """,
                (hash_token_value(reset_token), expires_at, user.user_id),
            )
        return reset_token

    def reset_password_with_token(self, *, email: str, token: str, new_password: str) -> bool:
        user = self.get_test_user_by_email(email)
        if user is None or not user.reset_token_hash or not user.reset_expires_at:
            return False
        if datetime.fromisoformat(user.reset_expires_at) < datetime.now(UTC):
            return False
        if not hmac.compare_digest(hash_token_value(token), user.reset_token_hash):
            return False
        with self._connect() as conn:
            conn.execute(
                """
                UPDATE isolated_test_users
                SET password_hash = ?, reset_token_hash = NULL, reset_expires_at = NULL
                WHERE user_id = ?;
                """,
                (hash_secret(new_password), user.user_id),
            )
        return True

    def get_preferences(
        self,
        user_id: str,
        default_display_name: str = "",
    ) -> AccountPreferencesRecord:
        now = datetime.now(UTC).isoformat()
        with self._connect() as conn:
            row = conn.execute(
                "SELECT * FROM user_account_preferences WHERE user_id = ?;",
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
                updated_at=str(row["updated_at"]),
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
        with self._connect() as conn:
            conn.execute(
                """
                INSERT INTO user_account_preferences (
                    user_id, display_name, daily_learning_minutes,
                    weekly_digest_enabled, telemetry_opt_in, updated_at
                ) VALUES (?, ?, ?, ?, ?, ?)
                ON CONFLICT(user_id) DO UPDATE SET
                    display_name = excluded.display_name,
                    daily_learning_minutes = excluded.daily_learning_minutes,
                    weekly_digest_enabled = excluded.weekly_digest_enabled,
                    telemetry_opt_in = excluded.telemetry_opt_in,
                    updated_at = excluded.updated_at;
                """,
                (
                    user_id,
                    display_name.strip(),
                    daily_learning_minutes,
                    1 if weekly_digest_enabled else 0,
                    1 if telemetry_opt_in else 0,
                    now,
                ),
            )
        return AccountPreferencesRecord(
            user_id=user_id,
            display_name=display_name.strip(),
            daily_learning_minutes=daily_learning_minutes,
            weekly_digest_enabled=weekly_digest_enabled,
            telemetry_opt_in=telemetry_opt_in,
            updated_at=now,
        )

    def has_workspace_import(self, user_id: str, source_client_id: str) -> bool:
        with self._connect() as conn:
            row = conn.execute(
                """
                SELECT 1 FROM workspace_imports
                WHERE user_id = ? AND source_client_id = ?;
                """,
                (user_id, source_client_id),
            ).fetchone()
            return row is not None

    def record_workspace_import(
        self,
        conn: sqlite3.Connection,
        *,
        user_id: str,
        source_client_id: str,
        counts: dict[str, int],
    ) -> None:
        conn.execute(
            """
            INSERT INTO workspace_imports (
                user_id, source_client_id, imported_counts_json, imported_at
            )
            VALUES (?, ?, ?, ?);
            """,
            (user_id, source_client_id, json.dumps(counts), datetime.now(UTC).isoformat()),
        )

    def import_verified_workspace(
        self,
        *,
        user_id: str,
        source_client_id: str,
        workspace_bundle: dict[str, Any],
    ) -> dict[str, int]:
        """Transactionally persist an extracted verified workspace bundle into SQLite."""
        import uuid

        imported_counts: dict[str, int] = {}
        with self._connect() as conn:
            def _tbl_exists(name: str) -> bool:
                return (
                    conn.execute(
                        "SELECT 1 FROM sqlite_master WHERE type='table' AND name=?;",
                        (name,),
                    ).fetchone()
                    is not None
                )

            conn.execute("BEGIN;")
            try:
                cp = workspace_bundle.get("career_profile")
                if cp and _tbl_exists("student_career_profiles"):
                    conn.execute(
                        """
                        INSERT OR IGNORE INTO student_career_profiles (
                            client_id, profile_json, updated_at
                        ) VALUES (?, ?, ?);
                        """,
                        (user_id, json.dumps(cp["profile"]), cp["updated_at"]),
                    )
                    imported_counts["student_career_profiles"] = 1

                sess_map: dict[str, str] = {}
                sessions = workspace_bundle.get("assessment_sessions", [])
                if sessions and _tbl_exists("assessment_sessions"):
                    for srow in sessions:
                        new_sid = str(uuid.uuid4())
                        sess_map[str(srow["id"])] = new_sid
                        conn.execute(
                            """
                            INSERT INTO assessment_sessions (
                                id, client_id, session_token_hash, assessment_id, starting_level,
                                status, current_difficulty, consecutive_correct,
                                consecutive_struggle, total_questions, delivered_question_ids_json,
                                difficulty_history_json, started_at, completed_at
                            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?);
                            """,
                            (
                                new_sid,
                                user_id,
                                srow["session_token_hash"],
                                srow["assessment_id"],
                                srow["starting_level"],
                                srow["status"],
                                srow["current_difficulty"],
                                srow["consecutive_correct"],
                                srow["consecutive_struggle"],
                                srow["total_questions"],
                                json.dumps(srow["delivered_question_ids"]),
                                json.dumps(srow["difficulty_history"]),
                                srow["started_at"],
                                srow["completed_at"],
                            ),
                        )
                    imported_counts["assessment_sessions"] = len(sessions)

                answers = workspace_bundle.get("assessment_answers", [])
                if answers and _tbl_exists("assessment_answers"):
                    ans_count = 0
                    for arow in answers:
                        mapped_sid = sess_map.get(str(arow["session_id"]))
                        if not mapped_sid:
                            continue
                        conn.execute(
                            """
                            INSERT INTO assessment_answers (
                                session_id, question_id, category, difficulty,
                                selected_index, skipped, is_correct, question_order, answered_at
                            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?);
                            """,
                            (
                                mapped_sid,
                                arow["question_id"],
                                arow["category"],
                                arow["difficulty"],
                                arow["selected_index"],
                                arow["skipped"],
                                arow["is_correct"],
                                arow["question_order"],
                                arow["answered_at"],
                            ),
                        )
                        ans_count += 1
                    imported_counts["assessment_answers"] = ans_count

                results = workspace_bundle.get("assessment_results", [])
                if results and _tbl_exists("assessment_results"):
                    for rrow in results:
                        new_sid = sess_map.get(str(rrow["session_id"]), str(uuid.uuid4()))
                        summary_obj = dict(rrow["summary"])
                        summary_obj["session_id"] = new_sid
                        conn.execute(
                            """
                            INSERT OR IGNORE INTO assessment_results (
                                session_id, client_id, assessment_id, overall_score, raw_accuracy,
                                demonstrated_level, evidence_sufficiency, summary_json, created_at
                            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?);
                            """,
                            (
                                new_sid,
                                user_id,
                                rrow["assessment_id"],
                                rrow["overall_score"],
                                rrow["raw_accuracy"],
                                rrow["demonstrated_level"],
                                rrow["evidence_sufficiency"],
                                json.dumps(summary_obj),
                                rrow["created_at"],
                            ),
                        )
                    imported_counts["assessment_results"] = len(results)

                sp = workspace_bundle.get("skill_profile")
                if sp and _tbl_exists("student_skill_profiles"):
                    sp_json = dict(sp["profile"])
                    sp_json["client_id"] = user_id
                    conn.execute(
                        """
                        INSERT OR IGNORE INTO student_skill_profiles (
                            client_id, overall_mastery, assessments_completed,
                            profile_json, updated_at
                        ) VALUES (?, ?, ?, ?, ?);
                        """,
                        (
                            user_id,
                            sp["overall_mastery"],
                            sp["assessments_completed"],
                            json.dumps(sp_json),
                            sp["updated_at"],
                        ),
                    )
                    imported_counts["student_skill_profiles"] = 1

                saved = workspace_bundle.get("saved_careers", [])
                if saved and _tbl_exists("saved_careers"):
                    for sc in saved:
                        conn.execute(
                            """
                            INSERT OR IGNORE INTO saved_careers (
                                client_id, career_id, notes, saved_at
                            ) VALUES (?, ?, ?, ?);
                            """,
                            (user_id, sc["career_id"], sc["notes"], sc["saved_at"]),
                        )
                    imported_counts["saved_careers"] = len(saved)

                rm = workspace_bundle.get("active_roadmap")
                if rm and _tbl_exists("learning_roadmaps"):
                    rm_payload = dict(rm["payload"])
                    rm_payload["client_id"] = user_id
                    conn.execute(
                        """
                        INSERT OR IGNORE INTO learning_roadmaps (
                            client_id, roadmap_id, career_id, version_number,
                            payload_json, updated_at
                        ) VALUES (?, ?, ?, ?, ?, ?);
                        """,
                        (
                            user_id,
                            str(uuid.uuid4()),
                            rm["career_id"],
                            rm["version_number"],
                            json.dumps(rm_payload),
                            rm["updated_at"],
                        ),
                    )
                    imported_counts["learning_roadmaps"] = 1

                tasks = workspace_bundle.get("roadmap_task_progress", [])
                if tasks and _tbl_exists("roadmap_task_progress"):
                    for tp in tasks:
                        conn.execute(
                            """
                            INSERT OR IGNORE INTO roadmap_task_progress (
                                client_id, career_id, task_id, completed,
                                completed_at, task_snapshot_json
                            ) VALUES (?, ?, ?, ?, ?, ?);
                            """,
                            (
                                user_id,
                                tp["career_id"],
                                tp["task_id"],
                                tp["completed"],
                                tp["completed_at"],
                                json.dumps(tp["task_snapshot"]),
                            ),
                        )
                    imported_counts["roadmap_task_progress"] = len(tasks)

                self.record_workspace_import(
                    conn,
                    user_id=user_id,
                    source_client_id=source_client_id,
                    counts=imported_counts,
                )
                conn.commit()
            except Exception:
                conn.rollback()
                raise
        return imported_counts

    def delete_all_user_data(self, user_id: str) -> dict[str, int]:
        """Atomically delete every application record owned by user_id."""
        deleted_counts: dict[str, int] = {}
        client_scoped_tables = (
            "resume_analyses",
            "mock_interview_sessions",
            "roadmap_update_history",
            "roadmap_task_progress",
            "learning_roadmaps",
            "skill_gap_snapshots",
            "saved_careers",
            "recommendation_snapshots",
            "student_career_profiles",
            "assessment_results",
            "assessment_sessions",
            "student_skill_profiles",
        )
        user_scoped_tables = (
            "ai_usage_logs",
            "mentor_messages",
            "mentor_conversations",
            "workspace_imports",
            "user_account_preferences",
            "isolated_test_users",
        )
        with self._connect() as conn:
            conn.execute("BEGIN;")
            for table in client_scoped_tables:
                exists = conn.execute(
                    "SELECT 1 FROM sqlite_master WHERE type='table' AND name=?;",
                    (table,),
                ).fetchone()
                if exists:
                    cur = conn.execute(f"DELETE FROM {table} WHERE client_id = ?;", (user_id,))  # noqa: S608
                    deleted_counts[table] = cur.rowcount
            for table in user_scoped_tables:
                exists = conn.execute(
                    "SELECT 1 FROM sqlite_master WHERE type='table' AND name=?;",
                    (table,),
                ).fetchone()
                if exists:
                    cur = conn.execute(f"DELETE FROM {table} WHERE user_id = ?;", (user_id,))  # noqa: S608
                    deleted_counts[table] = cur.rowcount
            conn.commit()
        return deleted_counts

    def export_all_user_data(self, user_id: str) -> dict[str, Any]:
        """Export sanitized application records owned strictly by user_id."""
        with self._connect() as conn:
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

            def _table_exists(name: str) -> bool:
                return (
                    conn.execute(
                        "SELECT 1 FROM sqlite_master WHERE type='table' AND name=?;",
                        (name,),
                    ).fetchone()
                    is not None
                )

            if _table_exists("student_career_profiles"):
                row = conn.execute(
                    """
                    SELECT profile_json, updated_at
                    FROM student_career_profiles WHERE client_id = ?;
                    """,
                    (user_id,),
                ).fetchone()
                out["career_profile"] = json.loads(row["profile_json"]) if row else None

            if _table_exists("student_skill_profiles"):
                row = conn.execute(
                    "SELECT profile_json FROM student_skill_profiles WHERE client_id = ?;",
                    (user_id,),
                ).fetchone()
                out["skill_profile"] = json.loads(row["profile_json"]) if row else None

            if _table_exists("assessment_results"):
                rows = conn.execute(
                    """
                    SELECT summary_json FROM assessment_results
                    WHERE client_id = ? ORDER BY created_at DESC;
                    """,
                    (user_id,),
                ).fetchall()
                out["assessment_results"] = [json.loads(r["summary_json"]) for r in rows]

            if _table_exists("saved_careers"):
                rows = conn.execute(
                    "SELECT career_id, notes, saved_at FROM saved_careers WHERE client_id = ?;",
                    (user_id,),
                ).fetchall()
                out["saved_careers"] = [dict(r) for r in rows]

            if _table_exists("recommendation_snapshots"):
                rows = conn.execute(
                    """
                    SELECT payload_json FROM recommendation_snapshots
                    WHERE client_id = ? ORDER BY created_at DESC;
                    """,
                    (user_id,),
                ).fetchall()
                out["recommendation_snapshots"] = [json.loads(r["payload_json"]) for r in rows]

            if _table_exists("skill_gap_snapshots"):
                rows = conn.execute(
                    """
                    SELECT payload_json FROM skill_gap_snapshots
                    WHERE client_id = ? ORDER BY created_at DESC;
                    """,
                    (user_id,),
                ).fetchall()
                out["skill_gap_snapshots"] = [json.loads(r["payload_json"]) for r in rows]

            if _table_exists("learning_roadmaps"):
                row = conn.execute(
                    "SELECT payload_json FROM learning_roadmaps WHERE client_id = ?;",
                    (user_id,),
                ).fetchone()
                out["active_roadmap"] = json.loads(row["payload_json"]) if row else None

            if _table_exists("mock_interview_sessions"):
                rows = conn.execute(
                    """
                    SELECT payload_json FROM mock_interview_sessions
                    WHERE client_id = ? ORDER BY created_at DESC;
                    """,
                    (user_id,),
                ).fetchall()
                out["mock_interviews"] = [json.loads(r["payload_json"]) for r in rows]

            if _table_exists("resume_analyses"):
                rows = conn.execute(
                    """
                    SELECT payload_json FROM resume_analyses
                    WHERE client_id = ? ORDER BY created_at DESC;
                    """,
                    (user_id,),
                ).fetchall()
                out["resume_analyses"] = [json.loads(r["payload_json"]) for r in rows]

        return out
