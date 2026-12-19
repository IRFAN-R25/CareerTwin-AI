"""Account profile management, data export, deletion, and consent-based workspace import."""

import hashlib
import hmac
import json
import sqlite3
from datetime import UTC, datetime
from typing import Any

import httpx
from fastapi import status

from app.core.auth import AuthenticatedUser, get_isolated_key_manager
from app.core.config import Settings
from app.core.exceptions import AppError
from app.repositories.auth_repository import AuthAndAccountRepositoryPort


class AccountService:
    """Manages verified user profile, export, account deletion, and safe workspace migration."""

    def __init__(
        self,
        *,
        auth_repo: AuthAndAccountRepositoryPort,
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

            workspace_bundle: dict[str, Any] = {}

            def _tbl_exists(name: str) -> bool:
                return (
                    conn.execute(
                        "SELECT 1 FROM sqlite_master WHERE type='table' AND name=?;",
                        (name,),
                    ).fetchone()
                    is not None
                )

            if _tbl_exists("student_career_profiles"):
                row = conn.execute(
                    """
                    SELECT profile_json, updated_at
                    FROM student_career_profiles WHERE client_id = ?;
                    """,
                    (source_client_id,),
                ).fetchone()
                if row:
                    workspace_bundle["career_profile"] = {
                        "profile": json.loads(row["profile_json"]),
                        "updated_at": row["updated_at"],
                    }

            sess_rows = conn.execute(
                "SELECT * FROM assessment_sessions WHERE client_id = ?;",
                (source_client_id,),
            ).fetchall()
            workspace_bundle["assessment_sessions"] = [
                {
                    "id": str(srow["id"]),
                    "session_token_hash": srow["session_token_hash"],
                    "assessment_id": srow["assessment_id"],
                    "starting_level": srow["starting_level"],
                    "status": srow["status"],
                    "current_difficulty": srow["current_difficulty"],
                    "consecutive_correct": srow["consecutive_correct"],
                    "consecutive_struggle": srow["consecutive_struggle"],
                    "total_questions": srow["total_questions"],
                    "delivered_question_ids": json.loads(srow["delivered_question_ids_json"]),
                    "difficulty_history": json.loads(srow["difficulty_history_json"]),
                    "started_at": srow["started_at"],
                    "completed_at": srow["completed_at"],
                }
                for srow in sess_rows
            ]

            if _tbl_exists("assessment_answers") and sess_rows:
                answers_out: list[dict[str, Any]] = []
                for srow in sess_rows:
                    sid = str(srow["id"])
                    arows = conn.execute(
                        "SELECT * FROM assessment_answers WHERE session_id = ?;",
                        (sid,),
                    ).fetchall()
                    for arow in arows:
                        answers_out.append(
                            {
                                "session_id": sid,
                                "question_id": arow["question_id"],
                                "category": arow["category"],
                                "difficulty": arow["difficulty"],
                                "selected_index": arow["selected_index"],
                                "skipped": bool(arow["skipped"]),
                                "is_correct": bool(arow["is_correct"]),
                                "question_order": int(arow["question_order"]),
                                "answered_at": arow["answered_at"],
                            }
                        )
                workspace_bundle["assessment_answers"] = answers_out

            if _tbl_exists("assessment_results"):
                res_rows = conn.execute(
                    "SELECT * FROM assessment_results WHERE client_id = ?;",
                    (source_client_id,),
                ).fetchall()
                workspace_bundle["assessment_results"] = [
                    {
                        "session_id": str(rrow["session_id"]),
                        "assessment_id": rrow["assessment_id"],
                        "overall_score": rrow["overall_score"],
                        "raw_accuracy": rrow["raw_accuracy"],
                        "demonstrated_level": rrow["demonstrated_level"],
                        "evidence_sufficiency": rrow["evidence_sufficiency"],
                        "summary": json.loads(rrow["summary_json"]),
                        "created_at": rrow["created_at"],
                    }
                    for rrow in res_rows
                ]

            if _tbl_exists("student_skill_profiles"):
                sp = conn.execute(
                    "SELECT * FROM student_skill_profiles WHERE client_id = ?;",
                    (source_client_id,),
                ).fetchone()
                if sp:
                    workspace_bundle["skill_profile"] = {
                        "overall_mastery": sp["overall_mastery"],
                        "assessments_completed": sp["assessments_completed"],
                        "profile": json.loads(sp["profile_json"]),
                        "updated_at": sp["updated_at"],
                    }

            if _tbl_exists("saved_careers"):
                sc_rows = conn.execute(
                    "SELECT * FROM saved_careers WHERE client_id = ?;",
                    (source_client_id,),
                ).fetchall()
                workspace_bundle["saved_careers"] = [
                    {
                        "career_id": sc["career_id"],
                        "notes": sc["notes"],
                        "saved_at": sc["saved_at"],
                    }
                    for sc in sc_rows
                ]

            if _tbl_exists("learning_roadmaps"):
                rm = conn.execute(
                    "SELECT * FROM learning_roadmaps WHERE client_id = ?;",
                    (source_client_id,),
                ).fetchone()
                if rm:
                    workspace_bundle["active_roadmap"] = {
                        "career_id": rm["career_id"],
                        "version_number": rm["version_number"],
                        "payload": json.loads(rm["payload_json"]),
                        "updated_at": rm["updated_at"],
                    }

            if _tbl_exists("roadmap_task_progress"):
                tp_rows = conn.execute(
                    "SELECT * FROM roadmap_task_progress WHERE client_id = ?;",
                    (source_client_id,),
                ).fetchall()
                workspace_bundle["roadmap_task_progress"] = [
                    {
                        "career_id": tp["career_id"],
                        "task_id": tp["task_id"],
                        "completed": bool(tp["completed"]),
                        "completed_at": tp["completed_at"],
                        "task_snapshot": json.loads(tp["task_snapshot_json"]),
                    }
                    for tp in tp_rows
                ]

            if _tbl_exists("mock_interview_sessions"):
                iv_rows = conn.execute(
                    "SELECT * FROM mock_interview_sessions WHERE client_id = ?;",
                    (source_client_id,),
                ).fetchall()
                workspace_bundle["mock_interview_sessions"] = [
                    {
                        "career_id": iv["career_id"],
                        "career_title": iv["career_title"],
                        "mode": iv["mode"],
                        "status": iv["status"],
                        "payload": json.loads(iv["payload_json"]),
                        "created_at": iv["created_at"],
                        "completed_at": iv["completed_at"],
                    }
                    for iv in iv_rows
                ]

            if _tbl_exists("resume_analyses"):
                ra_rows = conn.execute(
                    "SELECT * FROM resume_analyses WHERE client_id = ?;",
                    (source_client_id,),
                ).fetchall()
                workspace_bundle["resume_analyses"] = [
                    {
                        "career_id": ra["career_id"],
                        "career_title": ra["career_title"],
                        "source_type": ra["source_type"],
                        "payload": json.loads(ra["payload_json"]),
                        "created_at": ra["created_at"],
                    }
                    for ra in ra_rows
                ]

        imported_counts = self._auth_repo.import_verified_workspace(
            user_id=user.user_id,
            source_client_id=source_client_id,
            workspace_bundle=workspace_bundle,
        )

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
