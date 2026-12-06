import pytest
from fastapi.testclient import TestClient

from backend.app.main import app
from backend.app.health.service import HealthService


@pytest.fixture
def health_service(monkeypatch):
    # Simulate healthy dependencies
    monkeypatch.setattr(
        HealthService, "check_postgres", lambda self: True
    )
    monkeypatch.setattr(
        HealthService, "check_redis",
        lambda self, prefix, default_port: True
    )
    monkeypatch.setattr(
        HealthService, "check_ollama", lambda self: True
    )

    return HealthService()


def test_all_dependencies_healthy(health_service):
    result = health_service.check_all()

    assert result["status"] == "ready"
    assert all(
        status == "healthy"
        for status in result["dependencies"].values()
    )


@pytest.mark.parametrize(
    "dependency",
    ["postgres", "redis", "queue_redis", "ollama"]
)
def test_dependency_failure(
    health_service, monkeypatch, dependency
):
    # Simulate one unavailable dependency
    if dependency == "postgres":
        monkeypatch.setattr(
            HealthService, "check_postgres", lambda self: False
        )

    elif dependency == "ollama":
        monkeypatch.setattr(
            HealthService, "check_ollama", lambda self: False
        )

    else:
        failed_prefix = (
            "REDIS" if dependency == "redis" else "QUEUE_REDIS"
        )

        monkeypatch.setattr(
            HealthService,
            "check_redis",
            lambda self, prefix, default_port: prefix != failed_prefix
        )

    result = health_service.check_all()

    assert result["status"] == "not_ready"
    assert result["dependencies"][dependency] == "unhealthy"

    for name, status in result["dependencies"].items():
        if name != dependency:
            assert status == "healthy"


def test_dependency_exception(health_service, monkeypatch):
    def unavailable(self):
        raise ConnectionError("Internal connection details")

    monkeypatch.setattr(
        HealthService, "check_postgres", unavailable
    )

    result = health_service.check_all()

    assert result["status"] == "not_ready"
    assert result["dependencies"]["postgres"] == "unhealthy"
    assert "Internal connection details" not in str(result)


def test_readiness_endpoint_healthy(health_service):
    client = TestClient(app)

    response = client.get("/ready")

    assert response.status_code == 200
    assert response.json()["status"] == "ready"


def test_readiness_endpoint_unhealthy(
    health_service, monkeypatch
):
    monkeypatch.setattr(
        HealthService, "check_postgres", lambda self: False
    )

    client = TestClient(app)
    response = client.get("/ready")

    assert response.status_code == 503
    assert response.json()["status"] == "not_ready"


def test_liveness_independent_of_readiness(
    health_service, monkeypatch
):
    monkeypatch.setattr(
        HealthService, "check_postgres", lambda self: False
    )

    client = TestClient(app)

    assert client.get("/health").status_code == 200
    assert client.get("/ready").status_code == 503


def test_readiness_is_public(
    health_service, mock_rate_limiter
):
    client = TestClient(app)
    client.headers.pop("X-API-Key", None)

    response = client.get("/ready")

    assert response.status_code == 200
    mock_rate_limiter.check.assert_not_called()


def test_readiness_recovery(health_service, monkeypatch):
    client = TestClient(app)

    monkeypatch.setattr(
        HealthService, "check_postgres", lambda self: False
    )

    assert client.get("/ready").status_code == 503

    monkeypatch.setattr(
        HealthService, "check_postgres", lambda self: True
    )

    assert client.get("/ready").status_code == 200