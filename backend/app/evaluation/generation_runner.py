import json
import os
from pathlib import Path
from time import perf_counter, sleep

import httpx
from dotenv import load_dotenv

from backend.app.evaluation.dataset_loader import (
    load_dataset,
    validate_index
)


load_dotenv()

BASE_URL = "http://127.0.0.1:8000"
TOP_K = 5

OUTPUT_PATH = Path(
    "backend/app/evaluation/generation_results.json"
)


def save_results(results: list[dict]):
    # Preserve progress after every question
    OUTPUT_PATH.write_text(
        json.dumps(results, indent=2, ensure_ascii=False),
        encoding="utf-8"
    )


def run_generation_evaluation():
    cases = load_dataset()

    # Verify ground truth references
    missing = validate_index(cases)

    if missing:
        raise RuntimeError(
            f"Missing ground truth chunks: {missing}"
        )

    # Load API credentials
    api_key = os.getenv("CODEPILOT_API_KEY")

    if not api_key:
        raise RuntimeError("API key is missing.")

    results = []
    start = perf_counter()

    with httpx.Client(
        base_url=BASE_URL,
        headers={"X-API-Key": api_key},
        timeout=180.0,
        trust_env=False
    ) as client:

        for index, case in enumerate(cases, start=1):
            query_start = perf_counter()

            # Prepare evaluation record
            record = {
                "case_id": case.id,
                "category": case.category,
                "query": case.query,
                "answerable": case.answerable,
                "expected_facts": case.expected_facts,
                "relevant_chunks": [
                    chunk.model_dump()
                    for chunk in case.relevant_chunks
                ]
            }

            try:
                # Execute the production RAG pipeline
                response = client.post(
                    "/chat",
                    json={
                        "query": case.query,
                        "top_k": TOP_K
                    }
                )

                response.raise_for_status()

                data = response.json()

                record.update({
                    "status": "success",
                    "response": data
                })

            except httpx.HTTPStatusError as exc:
                # Record HTTP failures
                record.update({
                    "status": "failed",
                    "error": type(exc).__name__,
                    "status_code": exc.response.status_code
                })

            except (httpx.HTTPError, ValueError) as exc:
                # Record connection and parsing failures
                record.update({
                    "status": "failed",
                    "error": type(exc).__name__
                })

            # Measure request latency
            latency = perf_counter() - query_start

            record["latency_seconds"] = round(latency, 4)

            results.append(record)

            # Save incremental benchmark results
            save_results(results)

            print(
                f"[{index}/{len(cases)}] "
                f"{case.id} | "
                f"{record['status']} | "
                f"Latency: {latency:.3f}s",
                flush=True
            )

            # Respect the API rate limit
            if index < len(cases):
                sleep(max(0, 6.1 - latency))

    # Collect successful requests
    successful = [
        result for result in results
        if result["status"] == "success"
    ]

    # Display benchmark summary
    print("\nGeneration Evaluation")
    print("-" * 50)
    print(f"Total cases: {len(cases)}")
    print(f"Successful requests: {len(successful)}")
    print(f"Failed requests: {len(cases) - len(successful)}")

    if successful:
        average_latency = sum(
            result["latency_seconds"]
            for result in successful
        ) / len(successful)

        print(f"Average latency: {average_latency:.3f}s")

    print(f"Total time: {perf_counter() - start:.3f}s")
    print(f"Results saved to: {OUTPUT_PATH}")

    return results


if __name__ == "__main__":
    run_generation_evaluation()