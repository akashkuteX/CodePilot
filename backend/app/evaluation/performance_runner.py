import math
import os
from concurrent.futures import ThreadPoolExecutor
from time import perf_counter, sleep
from statistics import mean

import httpx
from dotenv import load_dotenv

from backend.app.evaluation.dataset_loader import load_dataset

load_dotenv()

BASE_URL = "http://127.0.0.1:8000"
TOP_K = 5
REQUEST_COUNT = 5
TIMEOUT = 180.0


def percentile(values: list[float], p: float) -> float:
    # Calculate percentile using the nearest-rank method
    if not values:
        raise ValueError("Values cannot be empty.")

    if not 0 < p <= 100:
        raise ValueError("Percentile must be between 0 and 100.")

    ordered = sorted(values)
    rank = math.ceil((p / 100) * len(ordered))

    return ordered[rank - 1]


def execute_request(
    client: httpx.Client,
    query: str
) -> dict:

    start = perf_counter()

    result = {
        "query": query,
        "status": "failed",
        "status_code": None,
        "error": None
    }

    try:
        response = client.post(
            "/chat",
            json={
                "query": query,
                "top_k": TOP_K
            }
        )

        result["status_code"] = response.status_code

        response.raise_for_status()

        result["status"] = "success"

    except httpx.HTTPError as exc:
        result["error"] = type(exc).__name__

    result["latency"] = perf_counter() - start

    return result


def summarize(
    results: list[dict],
    duration: float
) -> dict:

    if not results or duration <= 0:
        raise ValueError("Invalid benchmark results.")

    successful = [
        result for result in results
        if result["status"] == "success"
    ]

    latencies = [
        result["latency"]
        for result in successful
    ]

    total = len(results)
    success_count = len(successful)
    failed_count = total - success_count

    summary = {
        "total_requests": total,
        "successful_requests": success_count,
        "failed_requests": failed_count,
        "rate_limited": sum(
            result["status_code"] == 429
            for result in results
        ),
        "error_rate": failed_count / total,
        "duration": duration,
        "throughput": success_count / duration
    }

    if latencies:
        summary.update({
            "average_latency": mean(latencies),
            "p50": percentile(latencies, 50),
            "p95": percentile(latencies, 95),
            "p99": percentile(latencies, 99),
            "min_latency": min(latencies),
            "max_latency": max(latencies)
        })

    return summary


def run_benchmark(
    client: httpx.Client,
    queries: list[str],
    concurrency: int
) -> dict:

    start = perf_counter()

    # Execute requests using a bounded thread pool
    with ThreadPoolExecutor(
        max_workers=concurrency
    ) as executor:

        results = list(
            executor.map(
                lambda query: execute_request(
                    client, query
                ),
                queries
            )
        )

    duration = perf_counter() - start

    for index, result in enumerate(results, start=1):
        print(
            f"Request {index} | "
            f"{result['status']} | "
            f"{result['latency']:.3f}s | "
            f"HTTP {result['status_code']}"
        )

    return summarize(results, duration)


def print_summary(name: str, summary: dict):

    print(f"\n{name}")
    print("-" * 50)

    for key, value in summary.items():
        if key == "error_rate":
            print(f"{key}: {value:.2%}")
        elif isinstance(value, float):
            print(f"{key}: {value:.4f}")
        else:
            print(f"{key}: {value}")


def main():

    api_key = os.getenv("CODEPILOT_API_KEY")

    if not api_key:
        raise RuntimeError("API key is missing.")

    cases = load_dataset()

    queries = [
        case.query
        for case in cases
        if case.answerable
    ][:REQUEST_COUNT]

    if len(queries) != REQUEST_COUNT:
        raise RuntimeError("Insufficient benchmark queries.")

    with httpx.Client(
        base_url=BASE_URL,
        headers={"X-API-Key": api_key},
        timeout=TIMEOUT,
        trust_env=False
    ) as client:

        # Warm up the model before measuring
        print("Warming up model...")

        warmup = execute_request(client, queries[0])

        if warmup["status"] != "success":
            raise RuntimeError(f"Warmup failed: {warmup}")

        # Allow the rate-limit window to expire
        print("Waiting for rate-limit window...")
        sleep(61)

        print("\nRunning sequential benchmark...")

        sequential = run_benchmark(
            client,
            queries,
            concurrency=1
        )

        print_summary("Sequential Results", sequential)

        print("\nRunning concurrent benchmark...")

        concurrent = run_benchmark(
            client,
            queries,
            concurrency=5
        )

        print_summary("Concurrent Results", concurrent)

        print("\nPerformance Comparison")
        print("-" * 50)

        if sequential["throughput"] > 0:
            ratio = (
                concurrent["throughput"]
                / sequential["throughput"]
            )

            print(f"Throughput ratio: {ratio:.2f}x")

        if (
            "average_latency" in sequential
            and "average_latency" in concurrent
        ):
            ratio = (
                concurrent["average_latency"]
                / sequential["average_latency"]
            )

            print(f"Latency ratio: {ratio:.2f}x")


if __name__ == "__main__":
    main()