"""Phase 10 tests: production config hardening, auth attacks, RLS SQL & perf benchmarks."""

import base64
import hashlib
import hmac
import json
import re
import time
from concurrent.futures import ThreadPoolExecutor
from datetime import UTC, datetime, timedelta
from pathlib import Path

import pytest
from app.core.auth import get_isolated_key_manager, verify_jwt_claims
from app.core.config import Settings
from app.core.exceptions import AppError
from app.main import create_app
from cryptography.hazmat.primitives import serialization
from fastapi.testclient import TestClient

REPO_ROOT = Path(__file__).resolve().parents[2]
STUDENT_UID = "10101010-1010-4010-8010-101010101010"


def test_production_config_fails_closed_when_unsafe_and_boots_when_valid() -> None:
    """Verify production settings block unsafe combinations and boot cleanly when valid."""
    with pytest.raises(ValueError, match="DEBUG must be false"):
        Settings(
            app_env="production",
            debug=True,
            supabase_url="https://demo.supabase.co",
            database_url="postgresql://user:pass@host:5432/db?sslmode=require",
        )

    with pytest.raises(ValueError, match="HTTPS"):
        Settings(
            app_env="production",
            supabase_url="http://insecure.supabase.co",
            database_url="postgresql://user:pass@host:5432/db?sslmode=require",
        )

    with pytest.raises(ValueError, match="PostgreSQL DATABASE_URL"):
        Settings(
            app_env="production",
            supabase_url="https://demo.supabase.co",
            database_url="",
        )

    valid_prod = Settings(
        app_env="production",
        app_version="0.10.0",
        cors_origins="https://app.careertwin.example",
        supabase_url="https://demo.supabase.co",
        database_url="postgresql://user:pass@host:5432/db?sslmode=require",
    )
    assert valid_prod.effective_auth_mode == "supabase"
    app = create_app(settings=valid_prod)
    # Production disables public OpenAPI docs by default
    assert app.docs_url is None and app.openapi_url is None
    with TestClient(app) as client:
        res = client.get("/api/v1/version")
        assert res.status_code == 200
        assert res.json()["version"] == "0.10.0"
        assert res.headers["Permissions-Policy"] == "camera=(), microphone=(), geolocation=()"


def test_jwt_rejects_algorithm_confusion_wrong_audience_and_role(tmp_path: Path) -> None:
    """Verify HS256 public-key confusion, bad aud/iss, and non-authenticated role rejection."""
    settings = Settings(
        app_env="test",
        auth_mode="isolated_test",
        database_path=str(tmp_path / "phase10_sec.db"),
    )
    mgr = get_isolated_key_manager()
    pub_pem = mgr._public_key.public_bytes(
        encoding=serialization.Encoding.PEM,
        format=serialization.PublicFormat.SubjectPublicKeyInfo,
    )
    now = datetime.now(UTC)

    def _b64(raw: bytes) -> str:
        return base64.urlsafe_b64encode(raw).rstrip(b"=").decode("ascii")

    hdr = _b64(json.dumps({"alg": "HS256", "typ": "JWT"}).encode())
    claims_b = _b64(
        json.dumps(
            {
                "sub": STUDENT_UID,
                "iss": settings.resolved_jwt_issuer,
                "aud": settings.supabase_jwt_audience,
                "role": "authenticated",
                "exp": int((now + timedelta(minutes=15)).timestamp()),
            }
        ).encode()
    )
    sig = _b64(hmac.new(pub_pem, f"{hdr}.{claims_b}".encode(), hashlib.sha256).digest())
    hs_forged = f"{hdr}.{claims_b}.{sig}"
    with pytest.raises(AppError) as exc_info:
        verify_jwt_claims(hs_forged, settings=settings)
    assert exc_info.value.status_code == 401

    none_hdr = _b64(json.dumps({"alg": "none", "typ": "JWT"}).encode())
    with pytest.raises(AppError) as none_exc:
        verify_jwt_claims(f"{none_hdr}.{claims_b}.", settings=settings)
    assert none_exc.value.status_code == 401

    wrong_role_tok, _, _ = mgr.issue_access_token(
        user_id=STUDENT_UID,
        email="anon@example.edu",
        full_name="Anon",
        email_verified=True,
        issuer=settings.resolved_jwt_issuer,
        audience=settings.supabase_jwt_audience,
        role="anon",
    )
    with pytest.raises(AppError) as role_exc:
        verify_jwt_claims(wrong_role_tok, settings=settings)
    assert role_exc.value.status_code == 403


def test_all_postgres_migrations_and_rollbacks_enforce_rls() -> None:
    """Verify every user-owned PostgreSQL table has RLS enabled, forced, and rollback DDL."""
    mig2 = (REPO_ROOT / "supabase" / "migrations" / "0002_phase7_schema_and_rls.sql").read_text(
        encoding="utf-8"
    )
    mig3 = (REPO_ROOT / "supabase" / "migrations" / "0003_phase8_ai_and_mentor.sql").read_text(
        encoding="utf-8"
    )
    rb2 = (REPO_ROOT / "supabase" / "migrations" / "0002_phase7_rollback.sql").read_text(
        encoding="utf-8"
    )
    rb3 = (REPO_ROOT / "supabase" / "migrations" / "0003_phase8_rollback.sql").read_text(
        encoding="utf-8"
    )

    combined_sql = mig2 + "\n" + mig3
    created_tables = re.findall(r"CREATE TABLE IF NOT EXISTS public\.([a-z_]+)", combined_sql)
    assert len(created_tables) >= 16
    for table in created_tables:
        assert f"'{table}'" in combined_sql, f"Table {table} missing from RLS enforcement array"
    assert "ENABLE ROW LEVEL SECURITY" in combined_sql
    assert "FORCE ROW LEVEL SECURITY" in combined_sql
    assert "(SELECT auth.uid()) = user_id" in combined_sql
    for table in ["ai_usage_logs", "mentor_conversations", "mentor_messages"]:
        assert table in rb3
    assert "DROP TABLE" in rb2 and "DROP TABLE" in rb3


def test_local_api_latency_and_concurrent_throughput(tmp_path: Path) -> None:
    """Measure real local p50/p95 latencies across core endpoints and concurrent safety."""
    settings = Settings(
        app_name="CareerTwin Perf Test",
        app_version="0.10.0",
        app_env="test",
        auth_mode="legacy_anonymous",
        database_path=str(tmp_path / "phase10_perf.db"),
        rate_limit_per_minute=2000,
        ai_provider="mock",
        log_level="WARNING",
        log_format="text",
    )
    app = create_app(settings=settings)
    headers = {"X-Client-ID": STUDENT_UID}

    def _p95(samples: list[float]) -> float:
        ordered = sorted(samples)
        idx = min(len(ordered) - 1, int(len(ordered) * 0.95))
        return round(ordered[idx], 2)

    with TestClient(app) as client:
        client.put(
            "/api/v1/profile",
            headers=headers,
            json={
                "department": "Computer Science",
                "academic_year": "3rd Year",
                "self_reported_skills": ["Python"],
                "career_interests": ["AI Engineering"],
                "preferred_roles": ["AI Engineer"],
                "experience_level": "intermediate",
                "daily_learning_minutes": 60,
                "short_term_goal": "Benchmark API responsiveness.",
                "long_term_goal": "Production readiness.",
            },
        )

        timings: dict[str, list[float]] = {
            "health": [],
            "recommendations": [],
            "analytics": [],
            "mentor": [],
        }
        for _ in range(10):
            for key, fn in (
                ("health", lambda: client.get("/api/v1/health")),
                ("recommendations", lambda: client.get("/api/v1/recommendations", headers=headers)),
                ("analytics", lambda: client.get("/api/v1/analytics/overview", headers=headers)),
                (
                    "mentor",
                    lambda: client.post(
                        "/api/v1/mentor/chat",
                        headers=headers,
                        json={"message": "What should I study today?"},
                    ),
                ),
            ):
                t0 = time.perf_counter()
                res = fn()
                timings[key].append((time.perf_counter() - t0) * 1000)
                assert res.status_code == 200

        # Concurrent analytics + health reads must succeed cleanly without SQLite lock failures
        with ThreadPoolExecutor(max_workers=6) as pool:
            futs = [
                pool.submit(client.get, "/api/v1/analytics/overview", headers=headers)
                for _ in range(12)
            ]
            statuses = [f.result().status_code for f in futs]
        assert all(s == 200 for s in statuses)

        for name, samples in timings.items():
            ordered = sorted(samples)
            p50 = round(ordered[len(ordered) // 2], 2)
            p95 = _p95(samples)
            print(f"PERF_BENCHMARK endpoint={name} p50_ms={p50} p95_ms={p95}")
            assert p95 < 2000.0, f"{name} p95 exceeded 2s: {p95} ms"
