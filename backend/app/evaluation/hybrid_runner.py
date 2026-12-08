from time import perf_counter
from statistics import mean

from backend.app.embeddings.service import EmbeddingService
from backend.app.storage.vector_repository import VectorRepository
from backend.app.retrieval.persistent_search import PersistentSearchEngine
from backend.app.evaluation.dataset_loader import (
    load_dataset,
    validate_index
)
from backend.app.evaluation.retrieval_evaluator import RetrievalEvaluator


K_VALUES = (3, 5, 10)


def compare_hits(semantic_metrics, hybrid_metrics):

    # Identify successful queries in each mode
    semantic_hits = {
        metric.case_id
        for metric in semantic_metrics
        if metric.hit
    }

    hybrid_hits = {
        metric.case_id
        for metric in hybrid_metrics
        if metric.hit
    }

    return {
        "recovered": sorted(hybrid_hits - semantic_hits),
        "regressed": sorted(semantic_hits - hybrid_hits),
        "both_hit": sorted(semantic_hits & hybrid_hits)
    }


def run_hybrid_evaluation():

    cases = load_dataset()

    missing = validate_index(cases)

    if missing:
        raise RuntimeError(
            f"Missing ground truth chunks: {missing}"
        )

    cases = [case for case in cases if case.answerable]

    if not cases:
        raise RuntimeError("No answerable evaluation cases")

    # Share the same embedding model and repository
    embedding = EmbeddingService()
    repository = VectorRepository()

    engines = {
        mode: PersistentSearchEngine(
            embedding,
            repository,
            search_mode=mode
        )
        for mode in ("semantic", "hybrid")
    }

    evaluator = RetrievalEvaluator()

    metrics = {
        mode: {k: [] for k in K_VALUES}
        for mode in engines
    }

    latencies = {
        mode: {k: [] for k in K_VALUES}
        for mode in engines
    }

    # Warm up both retrieval strategies
    for engine in engines.values():
        engine.search(cases[0].query, top_k=10)

    start = perf_counter()

    for index, case in enumerate(cases, start=1):

        # Alternate execution order to reduce timing bias
        modes = (
            ("semantic", "hybrid")
            if index % 2
            else ("hybrid", "semantic")
        )

        for k in K_VALUES:
            for mode in modes:

                search_start = perf_counter()

                results = engines[mode].search(
                    case.query,
                    top_k=k
                )

                latency = perf_counter() - search_start

                latencies[mode][k].append(latency)

                metric = evaluator.evaluate(
                    case, results, k
                )

                metrics[mode][k].append(metric)

        print(
            f"[{index}/{len(cases)}] {case.id} | "
            f"Semantic R@5: "
            f"{metrics['semantic'][5][-1].recall:.2%} | "
            f"Hybrid R@5: "
            f"{metrics['hybrid'][5][-1].recall:.2%}"
        )

    # Aggregate metrics for both retrieval modes
    summaries = {
        mode: {
            k: evaluator.summarize(metrics[mode][k])
            for k in K_VALUES
        }
        for mode in engines
    }

    print("\nComparative Retrieval Evaluation")
    print("-" * 90)

    print(
        f"{'Mode':<12}"
        f"{'K':<5}"
        f"{'Precision':<13}"
        f"{'Recall':<13}"
        f"{'MRR':<12}"
        f"{'Hit Rate':<13}"
        f"{'Latency':<12}"
    )

    for k in K_VALUES:
        for mode in engines:

            summary = summaries[mode][k]
            latency = mean(latencies[mode][k])

            print(
                f"{mode:<12}"
                f"{k:<5}"
                f"{summary.mean_precision:<13.2%}"
                f"{summary.mean_recall:<13.2%}"
                f"{summary.mrr:<12.4f}"
                f"{summary.hit_rate:<13.2%}"
                f"{latency:.3f}s"
            )

    # Compare retrieval quality at K=5
    semantic = summaries["semantic"][5]
    hybrid = summaries["hybrid"][5]

    print("\nHybrid improvement at K=5")

    print(
        f"Precision change: "
        f"{(hybrid.mean_precision - semantic.mean_precision) * 100:+.2f} pp"
    )

    print(
        f"Recall change: "
        f"{(hybrid.mean_recall - semantic.mean_recall) * 100:+.2f} pp"
    )

    print(
        f"MRR change: "
        f"{hybrid.mrr - semantic.mrr:+.4f}"
    )

    print(
        f"Hit rate change: "
        f"{(hybrid.hit_rate - semantic.hit_rate) * 100:+.2f} pp"
    )

    semantic_latency = mean(latencies["semantic"][5])
    hybrid_latency = mean(latencies["hybrid"][5])

    print(
        f"Latency change: "
        f"{(hybrid_latency - semantic_latency) * 1000:+.2f} ms"
    )

    # Identify recovered and regressed queries
    comparison = compare_hits(
        metrics["semantic"][5],
        metrics["hybrid"][5]
    )

    case_lookup = {
        case.id: case.query
        for case in cases
    }

    for category in ("recovered", "regressed"):

        print(
            f"\n{category.capitalize()} queries "
            f"({len(comparison[category])}):"
        )

        for case_id in comparison[category]:
            print(f"{case_id}: {case_lookup[case_id]}")

        if not comparison[category]:
            print("None")

    print(f"\nQueries evaluated: {len(cases)}")

    print(
        f"Total evaluation time: "
        f"{perf_counter() - start:.3f}s"
    )

    return summaries, comparison


if __name__ == "__main__":
    run_hybrid_evaluation()