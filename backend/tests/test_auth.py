import pytest

from fastapi import HTTPException
from fastapi.testclient import TestClient

from backend.app.main import app
from backend.app.security.auth import (
    get_configured_api_key,
    verify_api_key,
)

TEST_API_KEY = "codepilot-test-key-not-for-production-123456"
@pytest.fixture(autouse=True)
def configure_auth_test_environment(monkeypatch):
    # Override the actual credential during tests
    monkeypatch.setenv("CODEPILOT_API_KEY", TEST_API_KEY)


def test_configured_api_key():
    assert get_configured_api_key() == TEST_API_KEY


def test_missing_configuration(monkeypatch):
    monkeypatch.delenv("CODEPILOT_API_KEY", raising=False)

    with pytest.raises(RuntimeError):
        get_configured_api_key()


def test_empty_configuration(monkeypatch):
    monkeypatch.setenv("CODEPILOT_API_KEY", "")

    with pytest.raises(RuntimeError):
        get_configured_api_key()


def test_short_api_key(monkeypatch):
    monkeypatch.setenv("CODEPILOT_API_KEY", "short-key")

    with pytest.raises(RuntimeError):
        get_configured_api_key()


def test_valid_api_key():
    assert verify_api_key(TEST_API_KEY) is None


def test_missing_api_key():
    with pytest.raises(HTTPException) as exc:
        verify_api_key(None)

    assert exc.value.status_code == 401


def test_incorrect_api_key():
    with pytest.raises(HTTPException) as exc:
        verify_api_key("incorrect-key")

    assert exc.value.status_code == 401


def test_empty_api_key():
    with pytest.raises(HTTPException) as exc:
        verify_api_key("")

    assert exc.value.status_code == 401


def test_sanitized_authentication_error():
    with pytest.raises(HTTPException) as exc:
        verify_api_key("incorrect-key")

    assert exc.value.detail == "Invalid or missing API key."
    assert TEST_API_KEY not in exc.value.detail


def test_public_health_endpoint():
    client = TestClient(app)

    # Remove automatically configured credentials
    client.headers.pop("X-API-Key", None)

    response = client.get("/health")

    assert response.status_code == 200


@pytest.mark.parametrize(
    "method, endpoint, body",
    [
        ("POST", "/index", None),
        ("POST", "/index/async", None),
        ("GET", "/jobs/test-job", None),
        ("POST", "/search", {"query": "test"}),
        ("POST", "/chat", {"query": "test"}),
        ("POST", "/complete", {"prefix": "def test():"}),
        ("POST", "/agent", {"query": "test"}),
    ]
)
def test_protected_endpoints_require_authentication(
    method,
    endpoint,
    body
):
    client = TestClient(app)

    # Simulate an unauthenticated client
    client.headers.pop("X-API-Key", None)

    response = client.request(
        method,
        endpoint,
        json=body
    )

    assert response.status_code == 401


def test_invalid_key_rejected_by_api():
    client = TestClient(app)

    response = client.post(
        "/index/async",
        headers={"X-API-Key": "invalid-key"}
    )

    assert response.status_code == 401


def test_openapi_security_scheme():
    schema = app.openapi()

    schemes = schema["components"]["securitySchemes"]

    assert any(
        scheme.get("type") == "apiKey"
        and scheme.get("name") == "X-API-Key"
        and scheme.get("in") == "header"
        for scheme in schemes.values()
    )