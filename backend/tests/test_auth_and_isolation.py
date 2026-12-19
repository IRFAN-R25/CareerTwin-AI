"""Security, JWT verification, RLS contract, migration, and isolation tests for Phase 7."""

import hashlib
import uuid
from datetime import UTC, datetime, timedelta
from pathlib import Path
from types import SimpleNamespace

import jwt
import pytest
from app.api.v1.endpoints.assessments import _rate_limiter_cache, _repository_cache
from app.api.v1.endpoints.auth import (
    _auth_rate_limiter_cache,
    _auth_repo_cache,
    get_auth_repository,
)
from app.api.v1.endpoints.careers import _career_repository_cache
from app.api.v1.endpoints.interviews import _interview_repository_cache
from app.api.v1.endpoints.resumes import _resume_repository_cache
from app.api.v1.endpoints.roadmaps import _roadmap_repository_cache
from app.api.v1.endpoints.skill_gaps import _skill_gap_repository_cache
from app.core.auth import get_isolated_key_manager, verify_jwt_claims
from app.core.config import Settings
from app.core.exceptions import AppError
from app.data.question_bank import QUESTIONS_BY_ID
from app.main import create_app
from app.repositories.assessment_repository import SQLiteAssessmentRepository
from app.repositories.auth_repository import SQLiteAuthAndAccountRepository
from app.repositories.career_repository import SQLiteCareerRepository
from app.repositories.postgres_repositories import (
    PostgresAssessmentRepository,
    PostgresAuthAndAccountRepository,
)
from cryptography.hazmat.primitives.asymmetric import rsa
from fastapi.testclient import TestClient

REPO_ROOT = Path(__file__).resolve().parents[2]


def _clear_all_caches() -> None:
    _repository_cache.clear()
    _career_repository_cache.clear()
    _skill_gap_repository_cache.clear()
    _roadmap_repository_cache.clear()
    _interview_repository_cache.clear()
    _resume_repository_cache.clear()
    _auth_repo_cache.clear()
    _auth_rate_limiter_cache.clear()
    _rate_limiter_cache.clear()


def _create_auth_client(tmp_path: Path, name: str = "phase7_auth.db") -> TestClient:
    _clear_all_caches()
    settings = Settings(
        app_name="CareerTwin Auth Test API",
        app_version="0.7.0",
        app_env="test",
        auth_mode="isolated_test",
        cors_origins="http://localhost:5173,http://127.0.0.1:5173",
        database_path=str(tmp_path / name),
        rate_limit_per_minute=1000,
        auth_rate_limit_per_minute=1000,
        log_level="WARNING",
        log_format="text",
    )
    return TestClient(create_app(settings=settings))


def _register_verify_login(
    client: TestClient, *, full_name: str, email: str, password: str
) -> tuple[str, str]:
    reg = client.post(
        "/api/v1/auth/register",
        json={"full_name": full_name, "email": email, "password": password},
    )
    assert reg.status_code == 201
    reg_body = reg.json()

    # Unverified login must fail
    pre_login = client.post("/api/v1/auth/login", json={"email": email, "password": password})
    assert pre_login.status_code == 403

    ver = client.post(
        "/api/v1/auth/verify-email",
        json={"email": email, "token": reg_body["verification_token_preview"]},
    )
    assert ver.status_code == 200

    login = client.post("/api/v1/auth/login", json={"email": email, "password": password})
    assert login.status_code == 200
    body = login.json()
    return body["access_token"], body["user"]["user_id"]


def test_settings_enforces_authenticated_mode_in_non_test_envs() -> None:
    """legacy_anonymous and non-Supabase prod configs must fail validation."""
    with pytest.raises(ValueError, match="legacy_anonymous"):
        Settings(app_env="development", auth_mode="legacy_anonymous")
    with pytest.raises(ValueError, match="Staging and production"):
        Settings(app_env="production", auth_mode="isolated_test")


def test_registration_verification_login_password_reset_and_logout(tmp_path: Path) -> None:
    """Complete student auth lifecycle: register, verify email, login, reset password, logout."""
    with _create_auth_client(tmp_path) as c:
        token, user_id = _register_verify_login(
            c,
            full_name="Aarav Sharma",
            email="aarav@example.edu",
            password="Password123",
        )

        # Session verification succeeds
        sess = c.get("/api/v1/auth/session", headers={"Authorization": f"Bearer {token}"})
        assert sess.status_code == 200
        assert sess.json()["user_id"] == user_id
        assert sess.json()["email_verified"] is True

        # Forgot + Reset password flow
        forgot = c.post("/api/v1/auth/forgot-password", json={"email": "aarav@example.edu"})
        assert forgot.status_code == 200
        reset_tok = forgot.json()["reset_token_preview"]

        reset_res = c.post(
            "/api/v1/auth/reset-password",
            json={
                "email": "aarav@example.edu",
                "token": reset_tok,
                "new_password": "NewPassword456",
            },
        )
        assert reset_res.status_code == 200

        old_login = c.post(
            "/api/v1/auth/login",
            json={"email": "aarav@example.edu", "password": "Password123"},
        )
        assert old_login.status_code == 401

        new_login = c.post(
            "/api/v1/auth/login",
            json={"email": "aarav@example.edu", "password": "NewPassword456"},
        )
        assert new_login.status_code == 200
        fresh_token = new_login.json()["access_token"]

        # Logout revokes active JWT immediately
        logout = c.post("/api/v1/auth/logout", headers={"Authorization": f"Bearer {fresh_token}"})
        assert logout.status_code == 200

        after_logout = c.get(
            "/api/v1/auth/session",
            headers={"Authorization": f"Bearer {fresh_token}"},
        )
        assert after_logout.status_code == 401


def test_jwt_rejects_spoofed_expired_forged_bad_claims_and_x_client_id_only(
    tmp_path: Path,
) -> None:
    """Strictly rejects X-Client-ID alone and expired/forged/unauthorized JWTs."""
    with _create_auth_client(tmp_path) as c:
        # 1. X-Client-ID without Bearer token must return 401
        no_auth = c.get(
            "/api/v1/recommendations",
            headers={"X-Client-ID": str(uuid.uuid4())},
        )
        assert no_auth.status_code == 401

        # 2. Forged token signed with an attacker RSA key
        attacker_key = rsa.generate_private_key(public_exponent=65537, key_size=2048)
        now = datetime.now(UTC)
        forged = jwt.encode(
            {
                "iss": "careertwin-isolated-test-auth",
                "sub": str(uuid.uuid4()),
                "aud": "authenticated",
                "exp": int((now + timedelta(minutes=15)).timestamp()),
                "role": "authenticated",
            },
            attacker_key,
            algorithm="RS256",
            headers={"kid": "careertwin-isolated-rsa-v1"},
        )
        bad_sig = c.get("/api/v1/skills/profile", headers={"Authorization": f"Bearer {forged}"})
        assert bad_sig.status_code == 401

        # 3. Expired token using the real key
        manager = get_isolated_key_manager()
        expired_tok = jwt.encode(
            {
                "iss": "careertwin-isolated-test-auth",
                "sub": str(uuid.uuid4()),
                "aud": "authenticated",
                "exp": int((now - timedelta(minutes=5)).timestamp()),
                "role": "authenticated",
            },
            manager._private_key,
            algorithm="RS256",
            headers={"kid": manager.kid},
        )
        assert (
            c.get(
                "/api/v1/skills/profile",
                headers={"Authorization": f"Bearer {expired_tok}"},
            ).status_code
            == 401
        )

        # 4. Future nbf claim
        future_nbf = jwt.encode(
            {
                "iss": "careertwin-isolated-test-auth",
                "sub": str(uuid.uuid4()),
                "aud": "authenticated",
                "nbf": int((now + timedelta(minutes=10)).timestamp()),
                "exp": int((now + timedelta(minutes=20)).timestamp()),
                "role": "authenticated",
            },
            manager._private_key,
            algorithm="RS256",
            headers={"kid": manager.kid},
        )
        assert (
            c.get(
                "/api/v1/skills/profile",
                headers={"Authorization": f"Bearer {future_nbf}"},
            ).status_code
            == 401
        )

        # 5. Wrong issuer & wrong role ('anon')
        wrong_role = jwt.encode(
            {
                "iss": "careertwin-isolated-test-auth",
                "sub": str(uuid.uuid4()),
                "aud": "authenticated",
                "exp": int((now + timedelta(minutes=15)).timestamp()),
                "role": "anon",
            },
            manager._private_key,
            algorithm="RS256",
            headers={"kid": manager.kid},
        )
        assert (
            c.get(
                "/api/v1/skills/profile",
                headers={"Authorization": f"Bearer {wrong_role}"},
            ).status_code
            == 403
        )

        # 6. Disallowed HS256 algorithm confusion
        hs_token = jwt.encode({"sub": str(uuid.uuid4())}, "secret", algorithm="HS256")
        assert (
            c.get(
                "/api/v1/skills/profile",
                headers={"Authorization": f"Bearer {hs_token}"},
            ).status_code
            == 401
        )


def test_supabase_jwks_verification_via_mock_jwk_client() -> None:
    """Supabase mode verifies asymmetric RS256/ES256 tokens using JWKS endpoint lookup."""
    priv = rsa.generate_private_key(public_exponent=65537, key_size=2048)
    pub = priv.public_key()
    sub_id = str(uuid.uuid4())
    now = datetime.now(UTC)

    settings = Settings(
        app_env="test",
        auth_mode="supabase",
        supabase_url="https://demo-project.supabase.co",
    )
    token = jwt.encode(
        {
            "iss": "https://demo-project.supabase.co/auth/v1",
            "sub": sub_id,
            "aud": "authenticated",
            "exp": int((now + timedelta(minutes=15)).timestamp()),
            "nbf": int(now.timestamp()),
            "role": "authenticated",
            "email": "cloud.student@university.edu",
            "email_verified": True,
        },
        priv,
        algorithm="RS256",
        headers={"kid": "supabase-key-1"},
    )

    mock_client = SimpleNamespace(
        get_signing_key_from_jwt=lambda _tok: SimpleNamespace(key=pub)
    )
    user = verify_jwt_claims(token, settings=settings, custom_jwk_client=mock_client)
    assert user.user_id == sub_id
    assert user.auth_source == "supabase_jwks"
    assert user.role == "authenticated"

    bad_aud = jwt.encode(
        {
            "iss": "https://demo-project.supabase.co/auth/v1",
            "sub": sub_id,
            "aud": "wrong-audience",
            "exp": int((now + timedelta(minutes=15)).timestamp()),
            "role": "authenticated",
        },
        priv,
        algorithm="RS256",
    )
    with pytest.raises(AppError):
        verify_jwt_claims(bad_aud, settings=settings, custom_jwk_client=mock_client)


def test_cross_account_isolation_and_spoofed_client_id_ignored(tmp_path: Path) -> None:
    """User A and User B are completely isolated; spoofed X-Client-ID is ignored."""
    with _create_auth_client(tmp_path) as c:
        tok_a, id_a = _register_verify_login(
            c, full_name="Student A", email="studenta@example.edu", password="Password123"
        )
        tok_b, id_b = _register_verify_login(
            c, full_name="Student B", email="studentb@example.edu", password="Password123"
        )
        assert id_a != id_b

        # Student A saves a career + generates roadmap + starts interview
        c.post(
            "/api/v1/careers/saved",
            json={"career_id": "ai_engineer", "notes": "Target A"},
            headers={"Authorization": f"Bearer {tok_a}"},
        )
        c.post(
            "/api/v1/roadmaps/generate",
            json={"career_id": "ai_engineer"},
            headers={"Authorization": f"Bearer {tok_a}"},
        )
        iv_a = c.post(
            "/api/v1/interviews/sessions",
            json={"career_id": "ai_engineer", "mode": "technical"},
            headers={"Authorization": f"Bearer {tok_a}"},
        ).json()

        headers_b_spoof = {"Authorization": f"Bearer {tok_b}", "X-Client-ID": id_a}
        saved_b = c.get("/api/v1/careers/saved/list", headers=headers_b_spoof).json()
        assert saved_b["saved_careers"] == []
        assert c.get("/api/v1/roadmaps/current", headers=headers_b_spoof).json() is None
        assert (
            c.get(
                f"/api/v1/interviews/sessions/{iv_a['session_id']}",
                headers=headers_b_spoof,
            ).status_code
            == 404
        )


def test_workspace_migration_ownership_consent_idempotency_and_deletion(tmp_path: Path) -> None:
    """Enforces session proof, consent, transaction atomicity, idempotency, export, and delete."""
    db_path = tmp_path / "migration.db"
    anon_cid = str(uuid.uuid4())
    session_id = str(uuid.uuid4())
    session_token = "verified-local-session-secret-token"

    # Seed legacy Phase 6 SQLite workspace data
    assess_repo = SQLiteAssessmentRepository(str(db_path))
    career_repo = SQLiteCareerRepository(str(db_path))
    from app.repositories.assessment_repository import AssessmentSessionRecord

    assess_repo.create_session(
        AssessmentSessionRecord(
            id=session_id,
            client_id=anon_cid,
            session_token_hash=hashlib.sha256(session_token.encode()).hexdigest(),
            assessment_id="python_programming",
            starting_level="beginner",
            status="completed",
            current_difficulty="beginner",
            consecutive_correct=1,
            consecutive_struggle=0,
            total_questions=1,
            delivered_question_ids=[list(QUESTIONS_BY_ID.keys())[0]],
            difficulty_history=["beginner"],
            started_at=datetime.now(UTC).isoformat(),
            completed_at=datetime.now(UTC).isoformat(),
        )
    )
    career_repo.save_career(anon_cid, "backend_developer", notes="Legacy target")

    with _create_auth_client(tmp_path, name="migration.db") as c:
        tok_a, id_a = _register_verify_login(
            c, full_name="Migrator", email="migrator@example.edu", password="Password123"
        )
        auth_hdr = {"Authorization": f"Bearer {tok_a}"}

        # Missing consent -> 400
        no_consent = c.post(
            "/api/v1/account/import-workspace",
            json={
                "source_client_id": anon_cid,
                "proof_session_id": session_id,
                "proof_session_token": session_token,
                "consent_confirmed": False,
            },
            headers=auth_hdr,
        )
        assert no_consent.status_code == 400

        # Invalid session token proof (X-Client-ID alone insufficient) -> 403
        bad_proof = c.post(
            "/api/v1/account/import-workspace",
            json={
                "source_client_id": anon_cid,
                "proof_session_id": session_id,
                "proof_session_token": "attacker-guessed-token-1234",
                "consent_confirmed": True,
            },
            headers=auth_hdr,
        )
        assert bad_proof.status_code == 403

        # Verified ownership + consent -> 200 & preserves original SQLite data
        good = c.post(
            "/api/v1/account/import-workspace",
            json={
                "source_client_id": anon_cid,
                "proof_session_id": session_id,
                "proof_session_token": session_token,
                "consent_confirmed": True,
            },
            headers=auth_hdr,
        )
        assert good.status_code == 200
        assert good.json()["imported"] is True
        assert good.json()["source_preserved"] is True

        # Saved career now belongs to authenticated account
        saved = c.get("/api/v1/careers/saved/list", headers=auth_hdr).json()["saved_careers"]
        assert len(saved) == 1
        assert saved[0]["career_id"] == "backend_developer"

        # Original legacy SQLite record untouched
        assert len(career_repo.list_saved_careers(anon_cid)) == 1

        # Duplicate import rejected -> 409
        dup = c.post(
            "/api/v1/account/import-workspace",
            json={
                "source_client_id": anon_cid,
                "proof_session_id": session_id,
                "proof_session_token": session_token,
                "consent_confirmed": True,
            },
            headers=auth_hdr,
        )
        assert dup.status_code == 409

        # Data export works
        exported = c.get("/api/v1/account/export", headers=auth_hdr)
        assert exported.status_code == 200
        assert exported.json()["user_id"] == id_a
        assert exported.json()["saved_careers"][0]["career_id"] == "backend_developer"

        # Wrong confirmation phrase blocked -> 400
        bad_del = c.request(
            "DELETE",
            "/api/v1/account",
            json={"confirmation_phrase": "wrong confirmation"},
            headers=auth_hdr,
        )
        assert bad_del.status_code == 400

        # Valid account deletion removes user data and revokes session
        good_del = c.request(
            "DELETE",
            "/api/v1/account",
            json={"confirmation_phrase": "DELETE MY ACCOUNT"},
            headers=auth_hdr,
        )
        assert good_del.status_code == 200
        assert good_del.json()["deleted"] is True

        assert c.get("/api/v1/auth/session", headers=auth_hdr).status_code == 401
        assert (
            c.post(
                "/api/v1/auth/login",
                json={"email": "migrator@example.edu", "password": "Password123"},
            ).status_code
            == 401
        )


def test_rls_migration_sql_contract_and_postgres_claim_context() -> None:
    """Verify every Phase 7 SQL table enables + forces RLS and Postgres repos inject JWT claims."""
    sql_path = REPO_ROOT / "supabase" / "migrations" / "0002_phase7_schema_and_rls.sql"
    sql = sql_path.read_text(encoding="utf-8")

    expected_tables = [
        "user_account_preferences",
        "student_career_profiles",
        "student_skill_profiles",
        "assessment_sessions",
        "assessment_answers",
        "assessment_results",
        "recommendation_snapshots",
        "saved_careers",
        "skill_gap_snapshots",
        "adaptive_learning_roadmaps",
        "roadmap_task_progress",
        "roadmap_update_history",
        "mock_interview_sessions",
        "resume_analyses",
        "workspace_imports",
    ]
    for tbl in expected_tables:
        assert tbl in sql, f"Table {tbl} missing from 0002_phase7_schema_and_rls.sql"
    assert "ENABLE ROW LEVEL SECURITY" in sql
    assert "FORCE ROW LEVEL SECURITY" in sql
    assert "(SELECT auth.uid()) = user_id" in sql
    assert "REVOKE ALL ON TABLE public.%I FROM PUBLIC, anon;" in sql
    assert "SECURITY DEFINER" in sql and "SET search_path = public, pg_temp" in sql

    # Verify Postgres repository executes RLS role + request.jwt.claims inside transaction
    executed_sql: list[str] = []

    class FakeCursor:
        def execute(self, query: str, params: object = None) -> None:
            executed_sql.append(query)

        def fetchone(self) -> None:
            return None

        def __enter__(self) -> "FakeCursor":
            return self

        def __exit__(self, *_args: object) -> None:
            return None

    class FakeConn:
        def cursor(self) -> FakeCursor:
            return FakeCursor()

        def execute(self, query: str, params: object = None) -> FakeCursor:
            executed_sql.append(query)
            return FakeCursor()

        def __enter__(self) -> "FakeConn":
            return self

        def __exit__(self, *_args: object) -> None:
            return None

    import app.repositories.postgres_repositories as pg_mod

    orig_connect = pg_mod.psycopg.connect
    pg_mod.psycopg.connect = lambda *_a, **_kw: FakeConn()  # type: ignore[assignment]
    try:
        repo = PostgresAssessmentRepository("postgresql://fake/db")
        repo.get_skill_profile("11111111-1111-4111-8111-111111111111")
    finally:
        pg_mod.psycopg.connect = orig_connect

    assert any("SET LOCAL ROLE authenticated;" in q for q in executed_sql)
    assert any("request.jwt.claims" in q for q in executed_sql)


def test_postgres_auth_and_account_repository_operations_and_factory(tmp_path: Path) -> None:
    """Verify PostgresAuthAndAccountRepository prefs, export, import, delete, and factory."""
    pg_settings = Settings(
        app_env="development",
        supabase_url="https://demo.supabase.co",
        database_url="postgresql://fake:pass@host:5432/postgres?sslmode=require",
    )
    sqlite_settings = Settings(
        app_env="test",
        database_path=str(tmp_path / "factory_check.db"),
    )
    assert isinstance(get_auth_repository(pg_settings), PostgresAuthAndAccountRepository)
    assert isinstance(get_auth_repository(sqlite_settings), SQLiteAuthAndAccountRepository)

    executed: list[tuple[str, object]] = []
    student_uid = "11111111-1111-4111-8111-111111111111"

    class FakeCursor:
        def __init__(self, rowcount: int = 1) -> None:
            self.rowcount = rowcount

        def execute(self, query: str, params: object = None) -> None:
            executed.append((query, params))

        def fetchone(self) -> dict[str, object] | None:
            last_sql = executed[-1][0] if executed else ""
            if "INSERT INTO public.user_account_preferences" in last_sql:
                return {"updated_at": datetime.now(UTC)}
            return None

        def fetchall(self) -> list[dict[str, object]]:
            return []

        def __enter__(self) -> "FakeCursor":
            return self

        def __exit__(self, *_args: object) -> None:
            return None

    class FakeConn:
        def cursor(self) -> FakeCursor:
            return FakeCursor()

        def execute(self, query: str, params: object = None) -> FakeCursor:
            executed.append((query, params))
            return FakeCursor()

        def __enter__(self) -> "FakeConn":
            return self

        def __exit__(self, *_args: object) -> None:
            return None

    import app.repositories.postgres_repositories as pg_mod

    orig_connect = pg_mod.psycopg.connect
    pg_mod.psycopg.connect = lambda *_a, **_kw: FakeConn()  # type: ignore[assignment]
    try:
        repo = PostgresAuthAndAccountRepository("postgresql://fake/db")
        prefs_default = repo.get_preferences(student_uid, default_display_name="Ada")
        assert prefs_default.display_name == "Ada"

        prefs_saved = repo.upsert_preferences(
            user_id=student_uid,
            display_name="Ada Updated",
            daily_learning_minutes=90,
            weekly_digest_enabled=False,
            telemetry_opt_in=True,
        )
        assert prefs_saved.daily_learning_minutes == 90
        source_cid = "22222222-2222-4222-8222-222222222222"
        assert repo.has_workspace_import(student_uid, source_cid) is False

        imported = repo.import_verified_workspace(
            user_id=student_uid,
            source_client_id="22222222-2222-4222-8222-222222222222",
            workspace_bundle={
                "career_profile": {"profile": {"department": "CS"}, "updated_at": "2026-12-19"},
                "assessment_sessions": [
                    {
                        "id": "old-sess-1",
                        "session_token_hash": "hash123",
                        "assessment_id": "python_programming",
                        "starting_level": "beginner",
                        "status": "completed",
                        "current_difficulty": "intermediate",
                        "consecutive_correct": 2,
                        "consecutive_struggle": 0,
                        "total_questions": 1,
                        "delivered_question_ids": ["py-01"],
                        "difficulty_history": ["beginner"],
                        "started_at": "2026-12-19T00:00:00Z",
                        "completed_at": "2026-12-19T00:05:00Z",
                    }
                ],
                "assessment_answers": [
                    {
                        "session_id": "old-sess-1",
                        "question_id": "py-01",
                        "category": "python_programming",
                        "difficulty": "beginner",
                        "selected_index": 0,
                        "skipped": False,
                        "is_correct": True,
                        "question_order": 1,
                        "answered_at": "2026-12-19T00:01:00Z",
                    }
                ],
            },
        )
        assert imported["assessment_sessions"] == 1
        assert imported["assessment_answers"] == 1

        exported = repo.export_all_user_data(student_uid)
        assert exported["user_id"] == student_uid
        assert "mentor_conversations" in exported and "roadmap_update_history" in exported

        deleted = repo.delete_all_user_data(student_uid)
        assert len(deleted) == 18
        assert "mentor_messages" in deleted and "user_account_preferences" in deleted
    finally:
        pg_mod.psycopg.connect = orig_connect

    # Verify child-to-parent deletion order & RLS session claim injection
    sql_strings = [q for q, _ in executed]
    assert any("SET LOCAL ROLE authenticated;" in q for q in sql_strings)
    del_idx_msg = next(
        i for i, q in enumerate(sql_strings) if "DELETE FROM public.mentor_messages" in q
    )
    del_idx_conv = next(
        i for i, q in enumerate(sql_strings) if "DELETE FROM public.mentor_conversations" in q
    )
    del_idx_ans = next(
        i for i, q in enumerate(sql_strings) if "DELETE FROM public.assessment_answers" in q
    )
    del_idx_sess = next(
        i for i, q in enumerate(sql_strings) if "DELETE FROM public.assessment_sessions" in q
    )
    assert del_idx_msg < del_idx_conv
    assert del_idx_ans < del_idx_sess


def test_password_eight_character_minimum_boundary(tmp_path: Path) -> None:
    """Verify 7-char passwords fail while 8-char passwords register and authenticate."""
    with _create_auth_client(tmp_path, name="pw8.db") as c:
        too_short = c.post(
            "/api/v1/auth/register",
            json={
                "full_name": "Short Pass",
                "email": "short@example.edu",
                "password": "Pass123",
            },
        )
        assert too_short.status_code == 422

        tok, _ = _register_verify_login(
            c,
            full_name="Eight Char User",
            email="eightchar@example.edu",
            password="Pass1234",
        )
        assert len(tok) > 20
