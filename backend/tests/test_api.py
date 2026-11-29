import pytest

from unittest.mock import Mock
from fastapi.testclient import TestClient

from backend.app.main import app
from backend.app.api.dependencies import (
    get_indexer,
    get_repo_path,
    get_search_engine,
    get_rag_engine
)


@pytest.fixture
def api_client():

    # Create mock services
    indexer = Mock()
    search_engine = Mock()
    rag_engine = Mock()

    # Replace actual dependencies
    app.dependency_overrides[get_indexer] = lambda: indexer
    app.dependency_overrides[get_search_engine] = lambda: search_engine
    app.dependency_overrides[get_rag_engine] = lambda: rag_engine
    app.dependency_overrides[get_repo_path] = lambda: "test_repo"

    # Avoid expensive lifespan initialization
    client = TestClient(app)

    try:
        yield client, indexer, search_engine, rag_engine

    finally:
        client.close()

        # Restore original dependencies
        app.dependency_overrides.clear()
def test_health(api_client):

    client, _, _, _ = api_client

    response = client.get("/health")

    assert response.status_code == 200
    assert response.json() == {"status": "healthy"}


def test_empty_query(api_client):

    client, _, search_engine, _ = api_client

    response = client.post("/search", json={
        "query": ""
    })

    assert response.status_code == 422
    search_engine.search.assert_not_called()


def test_whitespace_query(api_client):

    client, _, search_engine, _ = api_client

    response = client.post("/search", json={
        "query": "   "
    })

    assert response.status_code == 422
    search_engine.search.assert_not_called()


def test_negative_top_k(api_client):

    client, _, search_engine, _ = api_client

    response = client.post("/search", json={
        "query": "Explain embeddings",
        "top_k": -5
    })

    assert response.status_code == 422
    search_engine.search.assert_not_called()


def test_excessive_top_k(api_client):

    client, _, search_engine, _ = api_client

    response = client.post("/search", json={
        "query": "Explain embeddings",
        "top_k": 100
    })

    assert response.status_code == 422
    search_engine.search.assert_not_called()


def test_unknown_field(api_client):

    client, _, search_engine, _ = api_client

    response = client.post("/search", json={
        "query": "Explain embeddings",
        "unknown": True
    })

    assert response.status_code == 422
    search_engine.search.assert_not_called()