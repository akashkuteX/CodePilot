from unittest.mock import Mock

import pytest
from fastapi.testclient import TestClient

from backend.app.main import app
from backend.app.api.dependencies import get_agent_engine
from backend.app.agent.models import AgentResponse, ToolExecution


@pytest.fixture
def client():
    engine = Mock()

    app.dependency_overrides[get_agent_engine] = (
        lambda: engine
    )

    test_client = TestClient(app)

    yield test_client, engine

    test_client.close()
    app.dependency_overrides.pop(get_agent_engine, None)


def test_agent_success(client):
    http, engine = client

    engine.run.return_value = AgentResponse(
        answer="The file defines main.",
        iterations=2,
        tool_calls=[
            ToolExecution(
                name="read_file",
                arguments={"file_path": "main.py"},
                success=True,
                latency=0.1
            )
        ],
        total_latency=1.2,
        completed=True
    )

    response = http.post(
        "/agent",
        json={"query": "Read main.py"}
    )

    assert response.status_code == 200

    data = response.json()

    assert data["completed"] is True
    assert data["iterations"] == 2
    assert data["tool_calls"][0]["name"] == "read_file"


def test_empty_query(client):
    http, engine = client

    response = http.post(
        "/agent",
        json={"query": ""}
    )

    assert response.status_code == 422
    engine.run.assert_not_called()


def test_iteration_limit_response(client):
    http, engine = client

    engine.run.return_value = AgentResponse(
        answer="Maximum agent iterations reached.",
        iterations=5,
        tool_calls=[],
        total_latency=10.0,
        completed=False
    )

    response = http.post(
        "/agent",
        json={"query": "Investigate repository"}
    )

    assert response.status_code == 200
    assert response.json()["completed"] is False


def test_agent_unavailable(client):
    http, engine = client

    engine.run.side_effect = RuntimeError(
        "Model unavailable"
    )

    response = http.post(
        "/agent",
        json={"query": "Read main.py"}
    )

    assert response.status_code == 503


def test_unexpected_error(client):
    http, engine = client

    engine.run.side_effect = Exception(
        "Unexpected error"
    )

    response = http.post(
        "/agent",
        json={"query": "Read main.py"}
    )

    assert response.status_code == 500

import pytest
from fastapi.testclient import TestClient

TEST_API_KEY = "codepilot-test-key-not-for-production-123456"


@pytest.fixture(autouse=True)
def configure_test_authentication(monkeypatch):
    # Configure a test-only credential
    monkeypatch.setenv("CODEPILOT_API_KEY", TEST_API_KEY)

    original_init = TestClient.__init__

    def authenticated_init(self, *args, **kwargs):
        # Preserve existing client headers
        headers = dict(kwargs.get("headers") or {})
        headers.setdefault("X-API-Key", TEST_API_KEY)
        kwargs["headers"] = headers

        original_init(self, *args, **kwargs)

    # Authenticate existing regression test clients
    monkeypatch.setattr(
        TestClient,
        "__init__",
        authenticated_init
    )