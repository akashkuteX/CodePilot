from unittest.mock import MagicMock

import pytest
from redis.exceptions import ConnectionError

from backend.app.caching.service import CacheService
from backend.app.caching.keys import generate_cache_key


@pytest.fixture
def cache(monkeypatch):

    monkeypatch.setenv("CACHE_ENABLED", "true")

    service = CacheService()
    service.client.close()
    service.client = MagicMock()

    yield service

    service.close()


def test_deterministic_cache_key():

    first = generate_cache_key(
        "embedding", model="minilm", query="hello"
    )

    second = generate_cache_key(
        "embedding", query="hello", model="minilm"
    )

    assert first == second


def test_namespace_isolation():

    first = generate_cache_key("embedding", query="hello")
    second = generate_cache_key("search", query="hello")

    assert first != second


def test_version_invalidation():

    first = generate_cache_key(
        "search", version="v1", query="hello"
    )

    second = generate_cache_key(
        "search", version="v2", query="hello"
    )

    assert first != second


def test_model_invalidation():

    first = generate_cache_key(
        "embedding", model="model-a", query="hello"
    )

    second = generate_cache_key(
        "embedding", model="model-b", query="hello"
    )

    assert first != second


def test_cache_hit(cache):

    cache.client.get.return_value = "[1, 2, 3]"

    assert cache.get("key") == [1, 2, 3]
    assert cache.stats().hits == 1


def test_cache_miss(cache):

    cache.client.get.return_value = None

    assert cache.get("key") is None
    assert cache.stats().misses == 1


def test_cache_set(cache):

    assert cache.set("key", [1, 2, 3], ttl=60)

    cache.client.set.assert_called_once_with(
        "key", "[1, 2, 3]", ex=60
    )


def test_invalid_ttl(cache):

    with pytest.raises(ValueError):
        cache.set("key", "value", ttl=0)


def test_redis_read_failure(cache):

    cache.client.get.side_effect = ConnectionError()

    assert cache.get("key") is None
    assert cache.stats().errors == 1


def test_redis_write_failure(cache):

    cache.client.set.side_effect = ConnectionError()

    assert cache.set("key", "value") is False
    assert cache.stats().errors == 1


def test_invalid_json(cache):

    cache.client.get.return_value = "invalid-json"

    assert cache.get("key") is None
    assert cache.stats().errors == 1


def test_disabled_cache(cache):

    cache.enabled = False

    assert cache.get("key") is None
    assert cache.set("key", "value") is False

    cache.client.get.assert_not_called()
    cache.client.set.assert_not_called()


def test_cache_hit_rate(cache):

    cache.client.get.side_effect = [
        "[1, 2, 3]",
        None
    ]

    cache.get("key")
    cache.get("missing")

    assert cache.stats().hit_rate == 0.5


def test_cache_delete(cache):

    cache.client.delete.return_value = 1

    assert cache.delete("key") is True

    cache.client.delete.assert_called_once_with("key")