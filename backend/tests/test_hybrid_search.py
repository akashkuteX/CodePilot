from unittest.mock import MagicMock

import pytest

from backend.app.indexing.models import CodeChunk
from backend.app.retrieval.models import SearchResult
from backend.app.retrieval.persistent_search import (
    PersistentSearchEngine
)
from backend.app.caching.serializers import (
    serialize_search,
    deserialize_search
)
from backend.app.rag.engine import RAGEngine


def make_result(chunk_id, score=0.8):
    return SearchResult(
        chunk=CodeChunk(
            chunk_id=chunk_id,
            file_path="example.py",
            symbol_name=chunk_id,
            chunk_type="function",
            start_line=1,
            end_line=3,
            code="def example(): pass",
            content_hash="hash"
        ),
        score=score
    )


@pytest.fixture
def services():
    embedding = MagicMock()
    embedding.embed.return_value = [0.1] * 384

    repository = MagicMock()
    repository.search.return_value = [
        make_result("A", 0.8),
        make_result("B", 0.6)
    ]
    repository.lexical_search.return_value = [
        make_result("B", 0.9),
        make_result("C", 0.7)
    ]

    return embedding, repository


def test_hybrid_search(services):
    embedding, repository = services

    engine = PersistentSearchEngine(
        embedding,
        repository,
        search_mode="hybrid"
    )

    results = engine.search("example", top_k=3)

    assert results[0].chunk.chunk_id == "B"
    assert results[0].search_mode == "hybrid"
    assert results[0].semantic_score == 0.6
    assert results[0].lexical_score == 0.9


def test_candidate_pool(services):
    embedding, repository = services

    engine = PersistentSearchEngine(
        embedding,
        repository,
        search_mode="hybrid"
    )

    engine.search("example", top_k=5)

    repository.search.assert_called_once_with(
        embedding.embed.return_value, 20
    )

    repository.lexical_search.assert_called_once_with(
        "example", 20
    )


def test_semantic_backward_compatibility(services):
    embedding, repository = services

    engine = PersistentSearchEngine(
        embedding, repository
    )

    results = engine.search("example")

    assert results[0].score == 0.8
    assert results[0].search_mode == "semantic"

    repository.lexical_search.assert_not_called()


def test_invalid_search_mode(services):
    embedding, repository = services

    with pytest.raises(ValueError):
        PersistentSearchEngine(
            embedding,
            repository,
            search_mode="invalid"
        )


def test_hybrid_serialization(services):
    embedding, repository = services

    engine = PersistentSearchEngine(
        embedding,
        repository,
        search_mode="hybrid"
    )

    results = engine.search("example")

    restored = deserialize_search(
        serialize_search(results)
    )

    assert restored == results


def test_legacy_serialization():
    result = make_result("A")
    data = serialize_search([result])

    for field in (
        "semantic_score",
        "lexical_score",
        "search_mode"
    ):
        data[0].pop(field)

    assert deserialize_search(data) == [result]


def test_cache_key_isolation(services):
    embedding, repository = services

    provider = MagicMock()
    provider.repo_path = "example"

    embedding.model_name = "test-model"
    embedding.dimensions = 384

    semantic = PersistentSearchEngine(
        embedding,
        repository,
        version_provider=provider
    )

    hybrid = PersistentSearchEngine(
        embedding,
        repository,
        version_provider=provider,
        search_mode="hybrid"
    )

    assert semantic._cache_key(
        "example", 5, "v1"
    ) != hybrid._cache_key(
        "example", 5, "v1"
    )


@pytest.mark.parametrize(
    "semantic, lexical, expected",
    [
        (0.8, None, True),
        (0.2, None, False),
        (None, 0.9, True),
        (0.2, 0.9, True),
        (None, None, False)
    ]
)
def test_hybrid_relevance(semantic, lexical, expected):

    engine = RAGEngine(
        MagicMock(),
        MagicMock(),
        MagicMock()
    )

    result = make_result("A", 0.032)
    result.search_mode = "hybrid"
    result.semantic_score = semantic
    result.lexical_score = lexical

    assert engine._is_relevant(result) == expected


def test_semantic_relevance():

    engine = RAGEngine(
        MagicMock(),
        MagicMock(),
        MagicMock()
    )

    assert engine._is_relevant(make_result("A", 0.8))
    assert not engine._is_relevant(make_result("B", 0.2))