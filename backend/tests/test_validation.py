"""Tests for request validation and centralized error handling."""

from app.core.config import Settings
from app.core.exceptions import AppError
from app.main import create_app
from fastapi.testclient import TestClient


def test_query_param_validation_error_format(client: TestClient) -> None:
    """Invalid query parameters should return structured 422 ErrorResponse."""
    response = client.get("/api/v1/health", params={"include_details": "not-a-bool"})
    assert response.status_code == 422

    body = response.json()
    assert body["status"] == "error"
    assert body["error"]["code"] == "VALIDATION_ERROR"
    assert isinstance(body["error"]["details"], list)
    assert len(body["error"]["details"]) >= 1


def test_unknown_route_returns_structured_404(client: TestClient) -> None:
    """Unknown API routes should return standardized 404 ErrorResponse."""
    response = client.get("/api/v1/nonexistent")
    assert response.status_code == 404

    body = response.json()
    assert body["status"] == "error"
    assert body["error"]["code"] == "HTTP_404"


def test_custom_app_error_handler(test_settings: Settings) -> None:
    """AppError should be serialized by the centralized handler."""
    app = create_app(settings=test_settings)

    @app.get("/api/v1/test-error")
    def trigger_error() -> None:
        raise AppError(message="Controlled failure", code="TEST_FAILURE", status_code=400)

    with TestClient(app) as local_client:
        response = local_client.get("/api/v1/test-error")

    assert response.status_code == 400
    body = response.json()
    assert body["status"] == "error"
    assert body["error"]["code"] == "TEST_FAILURE"
    assert body["error"]["message"] == "Controlled failure"
