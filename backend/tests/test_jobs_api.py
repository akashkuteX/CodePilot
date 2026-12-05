from unittest.mock import MagicMock

import pytest
from fastapi.testclient import TestClient
from redis.exceptions import ConnectionError

from backend.app.main import app


@pytest.fixture
def client(monkeypatch):

    queue_service = MagicMock()

    # Inject mocked application dependencies
    monkeypatch.setattr(
        app.state,
        "queue_service",
        queue_service,
        raising=False,
    )

    monkeypatch.setattr(
        app.state,
        "repo_path",
        "D:/CodePilot",
        raising=False,
    )

    return TestClient(app), queue_service


def test_submit_indexing_job(client):

    http, service = client

    service.enqueue.return_value.id = "job-123"

    response = http.post("/index/async")

    assert response.status_code == 202
    assert response.json() == {
        "job_id": "job-123",
        "status": "queued",
    }

    service.enqueue.assert_called_once()


def test_submit_when_queue_unavailable(client):

    http, service = client

    service.enqueue.side_effect = ConnectionError(
        "Redis unavailable"
    )

    response = http.post("/index/async")

    assert response.status_code == 503


def test_get_running_job(client):

    http, service = client

    service.get_job_details.return_value = {
        "job_id": "job-123",
        "status": "running",
        "retries_left": 2,
    }

    response = http.get("/jobs/job-123")

    assert response.status_code == 200
    assert response.json()["status"] == "running"
    assert response.json()["result"] is None


def test_get_completed_job(client):

    http, service = client

    service.get_job_details.return_value = {
        "job_id": "job-123",
        "status": "completed",
        "retries_left": 2,
        "result": {
            "added_files": 0,
            "modified_files": 0,
            "deleted_files": 0,
            "unchanged_files": 96,
            "generated_embeddings": 0,
            "reused_embeddings": 0,
            "deleted_chunks": 0,
            "updated_metadata": 0,
            "total_latency": 6.15,
        },
    }

    response = http.get("/jobs/job-123")

    assert response.status_code == 200

    data = response.json()

    assert data["status"] == "completed"
    assert data["result"]["unchanged_files"] == 96
    assert data["result"]["generated_embeddings"] == 0


def test_get_failed_job(client):

    http, service = client

    service.get_job_details.return_value = {
        "job_id": "job-123",
        "status": "failed",
        "retries_left": 0,
        "error": "Indexing job failed.",
    }

    response = http.get("/jobs/job-123")

    assert response.status_code == 200
    assert response.json()["status"] == "failed"
    assert response.json()["retries_left"] == 0
    assert response.json()["result"] is None


def test_get_missing_job(client):

    http, service = client

    service.get_job_details.return_value = None

    response = http.get("/jobs/missing")

    assert response.status_code == 404


def test_get_job_when_queue_unavailable(client):

    http, service = client

    service.get_job_details.side_effect = ConnectionError(
        "Redis unavailable"
    )

    response = http.get("/jobs/job-123")

    assert response.status_code == 503