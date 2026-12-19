"""Tests for health and version API endpoints."""

from fastapi.testclient import TestClient


def test_health_endpoint_returns_healthy_status(client: TestClient) -> None:
    """GET /api/v1/health should return 200 with Phase 8 dependency readiness."""
    response = client.get("/api/v1/health")
    assert response.status_code == 200

    data = response.json()
    assert data["status"] == "healthy"
    assert data["service"] == "CareerTwin AI Test API"
    assert data["environment"] == "test"
    assert data["phase"] == "Phase 8 — Advanced AI Intelligence & Personalized Career Mentor"
    assert "timestamp" in data

    deps = {dep["name"]: dep["status"] for dep in data["dependencies"]}
    assert deps["sqlite_local_persistence"] == "connected"
    assert deps["supabase_postgresql"] == "not_configured"
    assert deps["supabase_auth"] == "not_configured"
    assert deps["ai_intelligence_engine"] == "not_configured"


def test_health_endpoint_can_omit_dependency_details(client: TestClient) -> None:
    """GET /api/v1/health?include_details=false should omit dependency details."""
    response = client.get("/api/v1/health", params={"include_details": "false"})
    assert response.status_code == 200
    assert response.json()["dependencies"] == []


def test_version_endpoint_returns_metadata(client: TestClient) -> None:
    """GET /api/v1/version should return semantic version and provider status."""
    response = client.get("/api/v1/version")
    assert response.status_code == 200

    data = response.json()
    assert data["version"] == "0.10.1"
    assert data["api_prefix"] == "/api/v1"
    assert data["ai_provider"] == "none"
    assert "python_version" in data


def test_security_headers_and_request_id_present(client: TestClient) -> None:
    """Responses should include security headers and request tracing header."""
    response = client.get("/api/v1/health", headers={"X-Request-ID": "trace-123"})
    assert response.status_code == 200
    assert response.headers["X-Request-ID"] == "trace-123"
    assert response.headers["X-Content-Type-Options"] == "nosniff"
    assert response.headers["X-Frame-Options"] == "DENY"
