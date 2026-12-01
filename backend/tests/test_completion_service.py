from unittest.mock import Mock

import httpx
import pytest

from backend.app.completion.service import CompletionService


@pytest.fixture
def service():
    instance = CompletionService()
    instance.client.close()
    instance.client = Mock()

    yield instance

    instance.close()


def test_successful_completion(service):
    # Mock Ollama response
    response = Mock()
    response.json.return_value = {
        "response": "return a + b",
        "eval_duration": 200_000_000,
        "eval_count": 5
    }

    service.client.post.return_value = response

    result = service.complete("def add(a, b):\n    ", "")

    assert result.completion == "return a + b"
    assert result.generated_tokens == 5
    assert result.generation_latency == 0.2


def test_context_limits(service):
    response = Mock()
    response.json.return_value = {"response": "pass"}
    service.client.post.return_value = response

    service.complete("a" * 5000, "b" * 2000)

    payload = service.client.post.call_args.kwargs["json"]

    expected = (
        "<|fim_prefix|>"
        + "a" * 3000
        + "<|fim_suffix|>"
        + "b" * 1000
        + "<|fim_middle|>"
    )

    assert payload["prompt"] == expected


def test_busy_service(service):
    service.lock.acquire()

    try:
        with pytest.raises(RuntimeError, match="busy"):
            service.complete("def add():", "")

        service.client.post.assert_not_called()
    finally:
        service.lock.release()


def test_timeout(service):
    service.client.post.side_effect = httpx.ReadTimeout(
        "Request timed out"
    )

    with pytest.raises(RuntimeError, match="timed out"):
        service.complete("def add():", "")


def test_lock_released_after_failure(service):
    service.client.post.side_effect = httpx.ConnectError(
        "Connection failed"
    )

    with pytest.raises(RuntimeError):
        service.complete("def add():", "")

    assert not service.lock.locked()


def test_model_unavailable(service):
    service.client.post.side_effect = httpx.ConnectError(
        "Connection failed"
    )

    with pytest.raises(RuntimeError, match="unavailable"):
        service.complete("def add():", "")