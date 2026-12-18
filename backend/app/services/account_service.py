"""Account profile management, data export, deletion, and consent-based workspace import."""

import hashlib
import hmac
import json
import sqlite3
import uuid
from datetime import UTC, datetime
from typing import Any

import httpx
from fastapi import status

from app.core.auth import AuthenticatedUser, get_isolated_key_manager
from app.core.config import Settings
from app.core.exceptions import AppError
from app.repositories.auth_repository import SQLiteAuthAndAccountRepository


class AccountService:
    """Manages verified user profile, export, account deletion, and safe workspace migration."""

    def __init__(
        self,
        *,
        auth_repo: SQLiteAuthAndAccountRepository,
        settings: Settings,
    ) -> None:
        self._auth_repo = auth_repo
        self._settings = settings

    def get_account_profile(self, *, user: AuthenticatedUser) -> dict[str, Any]:
        prefs = self._auth_repo.get_preferences(
            user.user_id,
            default_display_name=(user.email or "Student"),
        )
        return {
            "user_id": user.user_id,
            "email": user.email,
            "email_verified": user.email_verified,
            "display_name": prefs.display_name,
            "daily_learning_minutes": prefs.daily_learning_minutes,
            "weekly_digest_enabled": prefs.weekly_digest_enabled,
            "telemetry_opt_in": prefs.telemetry_opt_in,
            "auth_mode": self._settings.effective_auth_mode,
            "updated_at": prefs.updated_at,
        }

    def update_account_profile(
        self,
        *,
        user: AuthenticatedUser,
        display_name: str,
        daily_learning_minutes: int,
        weekly_digest_enabled: bool,
        telemetry_opt_in: bool,
    ) -> dict[str, Any]:
        prefs = self._auth_repo.upsert_preferences(
            user_id=user.user_id,
            display_name=display_name,
            daily_learning_minutes=daily_learning_minutes,
            weekly_digest_enabled=weekly_digest_enabled,
            telemetry_opt_in=telemetry_opt_in,
        )
        return {
            "user_id": user.user_id,
            "email": user.email,
            "email_verified": user.email_verified,
            "display_name": prefs.display_name,
            "daily_learning_minutes": prefs.daily_learning_minutes,
            "weekly_digest_enabled": prefs.weekly_digest_enabled,
            "telemetry_opt_in": prefs.telemetry_opt_in,
            "auth_mode": self._settings.effective_auth_mode,
            "updated_at": prefs.updated_at,
        }

    def export_user_data(self, *, user: AuthenticatedUser) -> dict[str, Any]:
        """Export user-owned application records without secrets or resume PII."""
        return self._auth_repo.export_all_user_data(user.user_id)

    def import_anonymous_workspace(
        self,
        *,
        user: AuthenticatedUser,
        source_client_id: str,
        proof_session_id: str,
        proof_session_token: str,
        consent_confirmed: bool,
    ) -> dict[str, Any]:
        """Transactionally import a verified local SQLite workspace without deleting source rows."""
        if not consent_confirmed:
            raise AppError(
                message="Explicit user consent is required before importing workspace data.",
                code="IMPORT_CONSENT_REQUIRED",
                status_code=status.HTTP_400_BAD_REQUEST,
            )

        if source_client_id == user.user_id:
            raise AppError(
                message="Source workspace matches your authenticated account ID.",
                code="INVALID_SOURCE_WORKSPACE",
                status_code=status.HTTP_400_BAD_REQUEST,
            )

        if self._auth_repo.has_workspace_import(user.user_id, source_client_id):
            raise AppError(
                message="This anonymous workspace has already been imported into your account.",
                code="WORKSPACE_ALREADY_IMPORTED",
                status_code=status.HTTP_409_CONFLICT,
            )

        with sqlite3.connect(self._settings.database_path, timeout=10.0) as conn:
            conn.row_factory = sqlite3.Row
            conn.execute("PRAGMA foreign_keys = ON;")

            # Never treat X-Client-ID alone as proof: require cryptographic session token match
            has_sessions_tbl = conn.execute(
                "SELECT 1 FROM sqlite_master WHERE type='table' AND name='assessment_sessions';"
            ).fetchone()
            if not has_sessions_tbl:
                raise AppError(
                    message=(
                        "No verifiable assessment session exists for this workspace; "
                        "anonymous ID alone is insufficient proof of ownership."
                    ),
                    code="WORKSPACE_OWNERSHIP_UNVERIFIED",
                    status_code=status.HTTP_403_FORBIDDEN,
                )

            proof_row = conn.execute(
                """
                SELECT session_token_hash FROM assessment_sessions
                WHERE id = ? AND client_id = ?;
                """,
                (proof_session_id, source_client_id),
            ).fetchone()
            if proof_row is None:
                raise AppError(
                    message=(
                        "Workspace ownership could not be verified from provided session proof. "
                        "X-Client-ID alone cannot authorize migration."
                    ),
                    code="WORKSPACE_OWNERSHIP_UNVERIFIED",
                    status_code=status.HTTP_403_FORBIDDEN,
                )

            supplied_hash = hashlib.sha256(proof_session_token.encode("utf-8")).hexdigest()
            if not hmac.compare_digest(supplied_hash, str(proof_row["session_token_hash"])):
                raise AppError(
                    message="Workspace session ownership proof is invalid.",
                    code="WORKSPACE_OWNERSHIP_UNVERIFIED",
                    status_code=status.HTTP_403_FORBIDDEN,
                )

            imported_counts: dict[str, int] = {}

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
                # 1. Career Profile
                if _tbl_exists("student_career_profiles"):
                    row = conn.execute(
                        """
                        SELECT profile_json, updated_at
                        FROM student_career_profiles WHERE client_id = ?;
                        """,
                        (source_client_id,),
                    ).fetchone()
                    if row:
                        conn.execute(
                            """
                            INSERT OR IGNORE INTO student_career_profiles (
                                client_id, profile_json, updated_at
                            )
                            VALUES (?, ?, ?);
                            """,
                            (user.user_id, row["profile_json"], row["updated_at"]),
                        )
                        imported_counts["student_career_profiles"] = 1

                # 2. Assessment sessions -> answers -> results (preserving session linkage)
                sess_map: dict[str, str] = {}
                sess_rows = conn.execute(
                    "SELECT * FROM assessment_sessions WHERE client_id = ?;",
                    (source_client_id,),
                ).fetchall()
                for srow in sess_rows:
                    new_sid = str(uuid.uuid4())
                    sess_map[str(srow["id"])] = new_sid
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
                            new_sid,
                            user.user_id,
                            srow["session_token_hash"],
                            srow["assessment_id"],
                            srow["starting_level"],
                            srow["status"],
                            srow["current_difficulty"],
                            srow["consecutive_correct"],
                            srow["consecutive_struggle"],
                            srow["total_questions"],
                            srow["delivered_question_ids_json"],
                            srow["difficulty_history_json"],
                            srow["started_at"],
                            srow["completed_at"],
                        ),
                    )
                imported_counts["assessment_sessions"] = len(sess_rows)

                if _tbl_exists("assessment_answers"):
                    ans_count = 0
                    for old_sid, new_sid in sess_map.items():
                        arows = conn.execute(
                            "SELECT * FROM assessment_answers WHERE session_id = ?;",
                            (old_sid,),
                        ).fetchall()
                        for arow in arows:
                            conn.execute(
                                """
                                INSERT INTO assessment_answers (
                                    session_id, question_id, category, difficulty,
                                    selected_index, skipped, is_correct, question_order, answered_at
                                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?);
                                """,
                                (
                                    new_sid,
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

                if _tbl_exists("assessment_results"):
                    res_rows = conn.execute(
                        "SELECT * FROM assessment_results WHERE client_id = ?;",
                        (source_client_id,),
                    ).fetchall()
                    for rrow in res_rows:
                        new_sid = sess_map.get(str(rrow["session_id"]), str(uuid.uuid4()))
                        summary_obj = json.loads(rrow["summary_json"])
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
                                user.user_id,
                                rrow["assessment_id"],
                                rrow["overall_score"],
                                rrow["raw_accuracy"],
                                rrow["demonstrated_level"],
                                rrow["evidence_sufficiency"],
                                json.dumps(summary_obj),
                                rrow["created_at"],
                            ),
                        )
                    imported_counts["assessment_results"] = len(res_rows)

                # 3. Skill profile
                if _tbl_exists("student_skill_profiles"):
                    sp = conn.execute(
                        "SELECT * FROM student_skill_profiles WHERE client_id = ?;",
                        (source_client_id,),
                    ).fetchone()
                    if sp:
                        sp_json = json.loads(sp["profile_json"])
                        sp_json["client_id"] = user.user_id
                        conn.execute(
                            """
                            INSERT OR IGNORE INTO student_skill_profiles (
                                client_id, overall_mastery, assessments_completed,
                                profile_json, updated_at
                            ) VALUES (?, ?, ?, ?, ?);
                            """,
                            (
                                user.user_id,
                                sp["overall_mastery"],
                                sp["assessments_completed"],
                                json.dumps(sp_json),
                                sp["updated_at"],
                            ),
                        )
                        imported_counts["student_skill_profiles"] = 1

                # 4. Saved careers
                if _tbl_exists("saved_careers"):
                    sc_rows = conn.execute(
                        "SELECT * FROM saved_careers WHERE client_id = ?;",
                        (source_client_id,),
                    ).fetchall()
                    for sc in sc_rows:
                        conn.execute(
                            """
                            INSERT OR IGNORE INTO saved_careers (
                                client_id, career_id, notes, saved_at
                            )
                            VALUES (?, ?, ?, ?);
                            """,
                            (user.user_id, sc["career_id"], sc["notes"], sc["saved_at"]),
                        )
                    imported_counts["saved_careers"] = len(sc_rows)

                # 5. Roadmap + task progress + history
                if _tbl_exists("learning_roadmaps"):
                    rm = conn.execute(
                        "SELECT * FROM learning_roadmaps WHERE client_id = ?;",
                        (source_client_id,),
                    ).fetchone()
                    if rm:
                        rm_payload = json.loads(rm["payload_json"])
                        rm_payload["client_id"] = user.user_id
                        conn.execute(
                            """
                            INSERT OR IGNORE INTO learning_roadmaps (
                                client_id, roadmap_id, career_id, version_number,
                                payload_json, updated_at
                            ) VALUES (?, ?, ?, ?, ?, ?);
                            """,
                            (
                                user.user_id,
                                str(uuid.uuid4()),
                                rm["career_id"],
                                rm["version_number"],
                                json.dumps(rm_payload),
                                rm["updated_at"],
                            ),
                        )
                        imported_counts["learning_roadmaps"] = 1

                if _tbl_exists("roadmap_task_progress"):
                    tp_rows = conn.execute(
                        "SELECT * FROM roadmap_task_progress WHERE client_id = ?;",
                        (source_client_id,),
                    ).fetchall()
                    for tp in tp_rows:
                        conn.execute(
                            """
                            INSERT OR IGNORE INTO roadmap_task_progress (
                                client_id, career_id, task_id, completed,
                                completed_at, task_snapshot_json
                            ) VALUES (?, ?, ?, ?, ?, ?);
                            """,
                            (
                                user.user_id,
                                tp["career_id"],
                                tp["task_id"],
                                tp["completed"],
                                tp["completed_at"],
                                tp["task_snapshot_json"],
                            ),
                        )
                    imported_counts["roadmap_task_progress"] = len(tp_rows)

                self._auth_repo.record_workspace_import(
                    conn,
                    user_id=user.user_id,
                    source_client_id=source_client_id,
                    counts=imported_counts,
                )
                conn.commit()
            except Exception:
                conn.rollback()
                raise

        return {
            "imported": True,
            "source_client_id": source_client_id,
            "target_user_id": user.user_id,
            "imported_counts": imported_counts,
            "source_preserved": True,
            "imported_at": datetime.now(UTC).isoformat(),
        }

    async def delete_account(
        self,
        *,
        user: AuthenticatedUser,
        confirmation_phrase: str,
    ) -> dict[str, Any]:
        """Delete user-owned records transactionally and delete Supabase Auth user if configured."""
        if confirmation_phrase.strip() != "DELETE MY ACCOUNT":
            raise AppError(
                message="Type exact confirmation phrase 'DELETE MY ACCOUNT' to confirm deletion.",
                code="INVALID_DELETION_CONFIRMATION",
                status_code=status.HTTP_400_BAD_REQUEST,
            )

        deleted_counts = self._auth_repo.delete_all_user_data(user.user_id)
        get_isolated_key_manager().revoke_jti(user.jti)

        supabase_deleted = False
        secret_key = self._settings.effective_supabase_secret_key
        if self._settings.supabase_configured and secret_key:
            base = self._settings.supabase_url.strip().rstrip("/")
            async with httpx.AsyncClient(timeout=8.0) as client:
                resp = await client.delete(
                    f"{base}/auth/v1/admin/users/{user.user_id}",
                    headers={
                        "apikey": secret_key,
                        "Authorization": f"Bearer {secret_key}",
                    },
                )
                if resp.status_code not in (200, 204, 404):
                    raise AppError(
                        message="Failed to delete Supabase Auth identity cleanly.",
                        code="SUPABASE_DELETE_FAILED",
                        status_code=status.HTTP_502_BAD_GATEWAY,
                    )
                supabase_deleted = True

        return {
            "deleted": True,
            "user_id": user.user_id,
            "deleted_record_counts": deleted_counts,
            "supabase_auth_deleted": supabase_deleted,
        }
