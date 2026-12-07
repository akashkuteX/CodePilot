from unittest.mock import MagicMock

import httpx
import pytest

from backend.app.evaluation.performance_runner import (
    percentile,
    summarize,
    execute_request,
    run_benchmark
)


def test_percentile():
    values = [40, 8, 24, 16, 32]

    assert percentile(values, 50) == 24
    assert percentile(values, 95) == 40
    assert percentile(values, 99) == 40


def test_empty_percentile():
    with pytest.raises(ValueError):
        percentile([], 95)


@pytest.mark.parametrize("p", [0, -1, 101])
def test_invalid_percentile(p):
    with pytest.raises(ValueError):
        percentile([1, 2, 3], p)


def test_successful_summary():
    results = [
        {
            "status": "success",
            "status_code": 200,
            "latency": latency
        }
        for latency in [8, 16, 24, 32, 40]
    ]

    summary = summarize(results, 40)

    assert summary["total_requests"] == 5
    assert summary["successful_requests"] == 5
    assert summary["failed_requests"] == 0
    assert summary["average_latency"] == 24
    assert summary["p95"] == 40
    assert summary["p99"] == 40
    assert summary["throughput"] == 0.125
    assert summary["error_rate"] == 0


def test_partial_failure():
    results = [
        {
            "status": "success",
            "status_code": 200,
            "latency": 8
        },
        {
            "status": "failed",
            "status_code": 429,
            "latency": 0.1
        }
    ]

    summary = summarize(results, 8)

    assert summary["successful_requests"] == 1
    assert summary["failed_requests"] == 1
    assert summary["rate_limited"] == 1
    assert summary["error_rate"] == 0.5
    assert summary["average_latency"] == 8
    assert summary["throughput"] == 0.125


def test_all_requests_failed():
    results = [
        {
            "status": "failed",
            "status_code": 503,
            "latency": 0.1
        }
    ]

    summary = summarize(results, 1)

    assert summary["error_rate"] == 1
    assert summary["throughput"] == 0
    assert "average_latency" not in summary
    assert "p95" not in summary


@pytest.mark.parametrize(
    "results,duration",
    [
        ([], 1),
        ([{"status": "success"}], 0)
    ]
)
def test_invalid_summary(results, duration):
    with pytest.raises(ValueError):
        summarize(results, duration)


def test_successful_request():
    client = MagicMock()

    client.post.return_value = httpx.Response(
        200,
        request=httpx.Request(
            "POST", "http://localhost:8000/chat"
        )
    )

    result = execute_request(client, "Example query")

    assert result["status"] == "success"
    assert result["status_code"] == 200
    assert result["latency"] >= 0


def test_rate_limited_request():
    client = MagicMock()

    client.post.return_value = httpx.Response(
        429,
        request=httpx.Request(
            "POST", "http://localhost:8000/chat"
        )
    )

    result = execute_request(client, "Example query")

    assert result["status"] == "failed"
    assert result["status_code"] == 429
    assert result["error"] == "HTTPStatusError"


def test_connection_failure():
    client = MagicMock()

    client.post.side_effect = httpx.ConnectError(
        "Connection failed"
    )

    result = execute_request(client, "Example query")

    assert result["status"] == "failed"
    assert result["status_code"] is None
    assert result["error"] == "ConnectError"


@pytest.mark.parametrize("concurrency", [1, 5])
def test_run_benchmark(concurrency):
    client = MagicMock()

    client.post.return_value = httpx.Response(
        200,
        request=httpx.Request(
            "POST", "http://localhost:8000/chat"
        )
    )

    queries = [f"Query {i}" for i in range(5)]

    summary = run_benchmark(
        client,
        queries,
        concurrency
    )

    assert summary["total_requests"] == 5
    assert summary["successful_requests"] == 5
    assert summary["failed_requests"] == 0
    assert client.post.call_count == 5
    assert summary["throughput"] > 0