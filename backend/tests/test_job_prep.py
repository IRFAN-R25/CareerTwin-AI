"""Tests for Phase 6 Intelligent Mock Interview & Resume Analyzer."""

import asyncio
import sqlite3
from pathlib import Path

from app.api.v1.endpoints.assessments import _rate_limiter_cache, _repository_cache
from app.api.v1.endpoints.careers import _career_repository_cache
from app.api.v1.endpoints.interviews import _interview_repository_cache
from app.api.v1.endpoints.resumes import _resume_repository_cache
from app.core.config import Settings
from app.data.career_catalog import CAREER_CATALOG
from app.main import create_app
from app.repositories.assessment_repository import SQLiteAssessmentRepository
from app.repositories.career_repository import SQLiteCareerRepository
from app.repositories.interview_repository import SQLiteInterviewRepository
from app.repositories.resume_repository import SQLiteResumeRepository
from app.services.ai_provider import AIProviderError, AIRequestContext, AIResponsePayload
from app.services.interview_service import InterviewService
from app.services.resume_parser import MAX_RESUME_BYTES
from app.services.resume_service import ResumeService
from fastapi.testclient import TestClient

CLIENT_A = "aaaa6666-1111-4111-8111-111111111111"
CLIENT_B = "bbbb6666-2222-4222-8222-222222222222"


def _build_minimal_pdf(text: str) -> bytes:
    """Create a valid minimal single-page uncompressed PDF containing ASCII text."""
    escaped = text.replace("\\", "\\\\").replace("(", "\\(").replace(")", "\\)")
    stream = f"BT /F1 12 Tf 72 720 Td ({escaped}) Tj ET".encode("latin-1")
    objects = [
        b"1 0 obj\n<< /Type /Catalog /Pages 2 0 R >>\nendobj\n",
        b"2 0 obj\n<< /Type /Pages /Kids [3 0 R] /Count 1 >>\nendobj\n",
        (
            b"3 0 obj\n<< /Type /Page /Parent 2 0 R /MediaBox [0 0 612 792] "
            b"/Contents 4 0 R /Resources << /Font << /F1 5 0 R >> >> >>\nendobj\n"
        ),
        (
            f"4 0 obj\n<< /Length {len(stream)} >>\nstream\n".encode("latin-1")
            + stream
            + b"\nendstream\nendobj\n"
        ),
        b"5 0 obj\n<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>\nendobj\n",
    ]
    out = bytearray(b"%PDF-1.4\n")
    offsets: list[int] = [0]
    for obj in objects:
        offsets.append(len(out))
        out.extend(obj)
    xref_pos = len(out)
    out.extend(f"xref\n0 {len(objects) + 1}\n".encode("latin-1"))
    out.extend(b"0000000000 65535 f \n")
    for off in offsets[1:]:
        out.extend(f"{off:010d} 00000 n \n".encode("latin-1"))
    out.extend(
        f"trailer\n<< /Size {len(objects) + 1} /Root 1 0 R >>\n"
        f"startxref\n{xref_pos}\n%%EOF\n".encode("latin-1")
    )
    return bytes(out)


def test_mock_interview_supports_all_15_careers_and_modes(client: TestClient) -> None:
    """All 15 career paths generate valid Technical and HR sessions."""
    for career in CAREER_CATALOG:
        for mode in ("technical", "hr"):
            res = client.post(
                "/api/v1/interviews/sessions",
                json={"career_id": career.id, "mode": mode},
                headers={"X-Client-ID": CLIENT_A},
            )
            assert res.status_code == 200
            body = res.json()
            assert body["career_id"] == career.id
            assert body["mode"] == mode
            assert len(body["questions"]) >= 2


def test_mock_interview_evaluation_history_isolation_and_duplicates(client: TestClient) -> None:
    """Answer evaluation returns transparent feedback, prevents duplicates, and isolates clients."""
    headers_a = {"X-Client-ID": CLIENT_A}
    headers_b = {"X-Client-ID": CLIENT_B}

    start = client.post(
        "/api/v1/interviews/sessions",
        json={"career_id": "backend_developer", "mode": "technical"},
        headers=headers_a,
    )
    assert start.status_code == 200
    session = start.json()
    session_id = session["session_id"]
    first_q = session["questions"][0]

    answer = (
        "First, I define Pydantic schemas for strict request validation so bad payloads return 422 "
        "status code responses cleanly. Next, parameterized SQL queries prevent SQL injection "
        "inside database transactions while centralized exception handlers mask internal traces."
    )
    sub = client.post(
        f"/api/v1/interviews/sessions/{session_id}/answers",
        json={"question_id": first_q["question_id"], "answer_text": answer},
        headers=headers_a,
    )
    assert sub.status_code == 200
    evaluated = sub.json()
    assert evaluated["answered_count"] == 1
    assert evaluated["evaluations"][0]["rubric_score"] > 40.0
    assert evaluated["evaluations"][0]["reference_answer"]
    assert "rule-based" in evaluated["evaluations"][0]["limitation_note"].lower()

    # Duplicate submission blocked
    dup = client.post(
        f"/api/v1/interviews/sessions/{session_id}/answers",
        json={"question_id": first_q["question_id"], "answer_text": answer},
        headers=headers_a,
    )
    assert dup.status_code == 409

    # Cross-workspace isolation
    other = client.get(f"/api/v1/interviews/sessions/{session_id}", headers=headers_b)
    assert other.status_code == 404

    hist_a = client.get("/api/v1/interviews/history", headers=headers_a)
    assert hist_a.status_code == 200
    assert len(hist_a.json()["history"]) == 1

    hist_b = client.get("/api/v1/interviews/history", headers=headers_b)
    assert hist_b.status_code == 200
    assert len(hist_b.json()["history"]) == 0


def test_resume_analyzer_pdf_and_txt_privacy_and_validation(
    client: TestClient, test_settings: Settings
) -> None:
    """Validates PDF/TXT extraction, JD matching, file security, and zero PII storage."""
    headers = {"X-Client-ID": CLIENT_A}
    resume_text = (
        "Summary: Backend Python developer. Education: B.Tech Computer Science. "
        "Skills: Python, FastAPI, PostgreSQL, SQL, REST APIs, Pytest. "
        "Projects: Built REST service reducing latency by 30% with 120 automated tests. "
        "Contact: candidate.private@example.com | +1-555-0199"
    )
    pdf_bytes = _build_minimal_pdf(resume_text)

    res = client.post(
        "/api/v1/resumes/analyze",
        headers=headers,
        data={
            "career_id": "backend_developer",
            "job_description": "Seeking Backend Developer with Python, FastAPI, Docker, and SQL.",
        },
        files={"file": ("synthetic_resume.pdf", pdf_bytes, "application/pdf")},
    )
    assert res.status_code == 200
    body = res.json()
    assert body["source_type"] == "pdf"
    assert body["keyword_coverage_percentage"] > 50.0
    assert body["jd_keyword_overlap_percentage"] is not None
    assert "docker" in body["missing_jd_keywords"]
    assert "Technical Skills" in body["present_sections"]

    # Spoofed PDF signature rejected
    spoof = client.post(
        "/api/v1/resumes/analyze",
        headers=headers,
        data={"career_id": "backend_developer"},
        files={"file": ("malware.pdf", b"MZ\x90\x00not-a-pdf", "application/pdf")},
    )
    assert spoof.status_code == 422

    # Unsupported extension rejected
    bad_ext = client.post(
        "/api/v1/resumes/analyze",
        headers=headers,
        data={"career_id": "backend_developer"},
        files={"file": ("resume.exe", b"binary payload here", "application/octet-stream")},
    )
    assert bad_ext.status_code == 415

    # Oversized upload rejected
    huge = client.post(
        "/api/v1/resumes/analyze",
        headers=headers,
        data={"career_id": "backend_developer"},
        files={"file": ("huge.txt", b"a" * (MAX_RESUME_BYTES + 10), "text/plain")},
    )
    assert huge.status_code == 413

    # Verify history persists without raw email/phone PII in SQLite payload
    hist = client.get("/api/v1/resumes/history", headers=headers)
    assert hist.status_code == 200
    assert len(hist.json()["history"]) == 1

    with sqlite3.connect(test_settings.database_path) as conn:
        rows = conn.execute("SELECT payload_json FROM resume_analyses").fetchall()
        assert len(rows) == 1
        stored_json = rows[0][0]
        assert "candidate.private@example.com" not in stored_json
        assert "555-0199" not in stored_json


def test_job_prep_persistence_and_ai_fallback(tmp_path: Path) -> None:
    """Interview and resume services cleanly fall back on AI error and persist across restarts."""
    db_file = str(tmp_path / "persist_job_prep.db")
    settings = Settings(
        app_name="CareerTwin Job Prep Test",
        app_version="0.7.0",
        app_env="test",
        auth_mode="legacy_anonymous",
        database_path=db_file,
        rate_limit_per_minute=1000,
    )
    _repository_cache.clear()
    _career_repository_cache.clear()
    _interview_repository_cache.clear()
    _resume_repository_cache.clear()
    _rate_limiter_cache.clear()

    app1 = create_app(settings=settings)
    with TestClient(app1) as c1:
        start = c1.post(
            "/api/v1/interviews/sessions",
            json={"career_id": "ai_engineer", "mode": "hr"},
            headers={"X-Client-ID": CLIENT_A},
        ).json()
        sid = start["session_id"]
        c1.post(
            f"/api/v1/interviews/sessions/{sid}/answers",
            json={
                "question_id": start["questions"][0]["question_id"],
                "answer_text": (
                    "In a recent Situation our team faced a build failure, my Task was root cause "
                    "triage, and my Action added schema validation and tests with a clean Result."
                ),
            },
            headers={"X-Client-ID": CLIENT_A},
        )

    _interview_repository_cache.clear()
    app2 = create_app(settings=settings)
    with TestClient(app2) as c2:
        loaded = c2.get(f"/api/v1/interviews/sessions/{sid}", headers={"X-Client-ID": CLIENT_A})
        assert loaded.status_code == 200
        assert loaded.json()["answered_count"] == 1

    class FailingProvider:
        provider_name = "mock-failing-llm"

        async def is_ready(self) -> bool:
            return True

        async def generate_structured(self, context: AIRequestContext) -> AIResponsePayload:
            raise AIProviderError("Simulated AI timeout")

    interview_svc = InterviewService(
        interview_repo=SQLiteInterviewRepository(db_file),
        career_repo=SQLiteCareerRepository(db_file),
        assessment_repo=SQLiteAssessmentRepository(db_file),
        ai_provider=FailingProvider(),
    )
    session = asyncio.run(
        interview_svc.start_session(client_id=CLIENT_A, career_id="ai_engineer", mode="technical")
    )
    evaluated = asyncio.run(
        interview_svc.submit_answer(
            client_id=CLIENT_A,
            session_id=session.session_id,
            question_id=session.questions[0].question_id,
            answer_text=(
                "We validate untrusted prompts using Pydantic schemas and bounded HTTP timeouts."
            ),
        )
    )
    assert evaluated.ai_provider_active is False
    assert evaluated.evaluation_engine == "rule_based_deterministic"

    resume_svc = ResumeService(
        resume_repo=SQLiteResumeRepository(db_file),
        ai_provider=FailingProvider(),
    )
    analyzed = asyncio.run(
        resume_svc.analyze_upload(
            client_id=CLIENT_A,
            career_id="ai_engineer",
            job_description="",
            filename="resume.txt",
            content_type="text/plain",
            raw_bytes=b"Skills: Python, FastAPI, Pydantic, RAG. Projects: Built evaluation suite.",
        )
    )
    assert analyzed.ai_provider_active is False
    assert analyzed.analysis_engine == "rule_based_deterministic"
