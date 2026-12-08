from unittest.mock import MagicMock, patch

import pytest

from backend.app.storage.vector_repository import VectorRepository


@pytest.fixture
def repository():
    return VectorRepository()


def test_lexical_search_returns_results(repository):

    row = (
        "chunk-1",
        "storage/repository.py",
        "get_chunk_metadata",
        "function",
        10,
        20,
        "def get_chunk_metadata(): pass",
        "hash-1",
        0.75
    )

    with patch(
        "backend.app.storage.vector_repository.get_connection"
    ) as mock_connection:

        conn = mock_connection.return_value.__enter__.return_value
        cursor = conn.cursor.return_value.__enter__.return_value
        cursor.fetchall.return_value = [row]

        results = repository.lexical_search(
            "get_chunk_metadata",
            top_k=5
        )

        assert len(results) == 1
        assert results[0].chunk.chunk_id == "chunk-1"
        assert results[0].chunk.symbol_name == "get_chunk_metadata"
        assert results[0].score == 0.75

        # Verify parameterized query execution
        args = cursor.execute.call_args.args
        assert args[1] == ("get_chunk_metadata", 5)


def test_lexical_search_no_matches(repository):

    with patch(
        "backend.app.storage.vector_repository.get_connection"
    ) as mock_connection:

        conn = mock_connection.return_value.__enter__.return_value
        cursor = conn.cursor.return_value.__enter__.return_value
        cursor.fetchall.return_value = []

        assert repository.lexical_search("unknown_symbol") == []


@pytest.mark.parametrize("query", ["", "   "])
def test_lexical_search_empty_query(repository, query):

    with pytest.raises(ValueError):
        repository.lexical_search(query)


@pytest.mark.parametrize("top_k", [0, -1])
def test_lexical_search_invalid_top_k(repository, top_k):

    with pytest.raises(ValueError):
        repository.lexical_search("metadata", top_k)