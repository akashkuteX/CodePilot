from fastapi.testclient import TestClient

from backend.app.main import app
from backend.app.security.rate_limiter import RateLimitResult


def test_request_within_limit(mock_rate_limiter, monkeypatch):
    from unittest.mock import MagicMock

    queue_service = MagicMock()
    queue_service.get_job_details.return_value = {
        "job_id": "job-123",
        "status": "running",
        "retries_left": 2
    }

    monkeypatch.setattr(
        app.state,
        "queue_service",
        queue_service,
        raising=False
    )

    client = TestClient(app)
    response = client.get("/jobs/job-123")

    assert response.status_code == 200
    assert response.headers["X-RateLimit-Limit"] == "120"
    assert response.headers["X-RateLimit-Remaining"] == "119"

    mock_rate_limiter.check.assert_called_once_with(
        identifier="authenticated",
        endpoint="/jobs/{job_id}",
        limit=120
    )


def test_rate_limit_exceeded(mock_rate_limiter):
    mock_rate_limiter.check.side_effect = None
    mock_rate_limiter.check.return_value = RateLimitResult(
        allowed=False,
        limit=10,
        remaining=0,
        retry_after=30
    )

    client = TestClient(app)

    response = client.post(
        "/chat",
        json={"query": "Explain indexing"}
    )

    assert response.status_code == 429
    assert response.json()["detail"] == "Rate limit exceeded."
    assert response.headers["Retry-After"] == "30"


def test_rate_limit_headers(mock_rate_limiter):
    mock_rate_limiter.check.side_effect = None
    mock_rate_limiter.check.return_value = RateLimitResult(
        allowed=False,
        limit=10,
        remaining=0,
        retry_after=45
    )

    client = TestClient(app)

    response = client.post(
        "/chat",
        json={"query": "Explain caching"}
    )

    assert response.headers["X-RateLimit-Limit"] == "10"
    assert response.headers["X-RateLimit-Remaining"] == "0"
    assert response.headers["X-RateLimit-Reset-After"] == "45"


def test_rate_limiter_unavailable(mock_rate_limiter):
    mock_rate_limiter.check.side_effect = RuntimeError(
        "Rate limiter unavailable."
    )

    client = TestClient(app)

    response = client.post(
        "/chat",
        json={"query": "Explain indexing"}
    )

    assert response.status_code == 503
    assert response.json()["detail"] == "Rate limiter unavailable."


def test_unauthorized_request_does_not_consume_quota(
    mock_rate_limiter
):
    client = TestClient(app)
    client.headers.pop("X-API-Key", None)

    response = client.post(
        "/chat",
        json={"query": "Explain indexing"}
    )

    assert response.status_code == 401
    mock_rate_limiter.check.assert_not_called()


def test_health_is_exempt(mock_rate_limiter):
    client = TestClient(app)

    response = client.get("/health")

    assert response.status_code == 200
    mock_rate_limiter.check.assert_not_called()


def test_job_ids_share_rate_limit(mock_rate_limiter):
    mock_rate_limiter.check.side_effect = None
    mock_rate_limiter.check.return_value = RateLimitResult(
        allowed=False,
        limit=120,
        remaining=0,
        retry_after=30
    )

    client = TestClient(app)

    assert client.get("/jobs/job-1").status_code == 429
    assert client.get("/jobs/job-2").status_code == 429

    assert mock_rate_limiter.check.call_count == 2

    for call in mock_rate_limiter.check.call_args_list:
        assert call.kwargs["endpoint"] == "/jobs/{job_id}"
        assert call.kwargs["limit"] == 120