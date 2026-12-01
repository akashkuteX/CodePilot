from unittest.mock import Mock

import pytest
from fastapi.testclient import TestClient

from backend.app.main import app
from backend.app.api.dependencies import get_completion_service
from backend.app.completion.models import CompletionResult


@pytest.fixture
def client():
    service = Mock()

    # Override the real completion service
    app.dependency_overrides[get_completion_service] = (
        lambda: service
    )

    test_client = TestClient(app)

    yield test_client, service

    # Clean up test dependencies
    test_client.close()
    app.dependency_overrides.clear()


def test_completion_success(client):
    test_client, service = client

    service.complete.return_value = CompletionResult(
        completion="return a + b",
        total_latency=0.223,
        generation_latency=0.210,
        generated_tokens=5
    )

    response = test_client.post(
        "/complete",
        json={
            "prefix": "def add(a, b):\n    ",
            "suffix": ""
        }
    )

    assert response.status_code == 200
    assert response.json()["completion"] == "return a + b"
    assert response.json()["generated_tokens"] == 5


def test_invalid_prefix(client):
    test_client, service = client

    response = test_client.post(
        "/complete",
        json={"prefix": "a" * 3001}
    )

    assert response.status_code == 422
    service.complete.assert_not_called()


def test_invalid_suffix(client):
    test_client, service = client

    response = test_client.post(
        "/complete",
        json={
            "prefix": "def add():",
            "suffix": "a" * 1001
        }
    )

    assert response.status_code == 422
    service.complete.assert_not_called()


def test_completion_busy(client):
    test_client, service = client

    service.complete.side_effect = RuntimeError(
        "Completion service is busy."
    )

    response = test_client.post(
        "/complete",
        json={"prefix": "def add():"}
    )

    assert response.status_code == 429


def test_completion_unavailable(client):
    test_client, service = client

    service.complete.side_effect = RuntimeError(
        "Completion model unavailable."
    )

    response = test_client.post(
        "/complete",
        json={"prefix": "def add():"}
    )

    assert response.status_code == 503


def test_unexpected_error(client):
    test_client, service = client

    service.complete.side_effect = ValueError(
        "Unexpected error"
    )

    response = test_client.post(
        "/complete",
        json={"prefix": "def add():"}
    )

    assert response.status_code == 500