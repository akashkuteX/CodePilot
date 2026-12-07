from time import perf_counter

from backend.app.embeddings.service import EmbeddingService
from backend.app.storage.vector_repository import VectorRepository
from backend.app.retrieval.persistent_search import PersistentSearchEngine
from backend.app.evaluation.dataset_loader import (
    load_dataset,
    validate_index
)
from backend.app.evaluation.retrieval_evaluator import RetrievalEvaluator


K_VALUES = (3, 5, 10)


def run_retrieval_evaluation():
    cases = load_dataset()

    # Verify ground truth references
    missing = validate_index(cases)

    if missing:
        raise RuntimeError(
            f"Missing ground truth chunks: {missing}"
        )

    cases = [case for case in cases if case.answerable]

    # Initialize retrieval without caching
    embedding_service = EmbeddingService()
    repository = VectorRepository()

    search_engine = PersistentSearchEngine(
        embedding_service,
        repository
    )

    evaluator = RetrievalEvaluator()

    metrics = {k: [] for k in K_VALUES}
    latencies = []

    start = perf_counter()

    for index, case in enumerate(cases, start=1):

        # Retrieve once using the largest K
        search_start = perf_counter()

        results = search_engine.search(
            case.query,
            top_k=max(K_VALUES)
        )

        latency = perf_counter() - search_start
        latencies.append(latency)

        # Evaluate different prefixes
        for k in K_VALUES:
            result = evaluator.evaluate(case, results, k)
            metrics[k].append(result)

        print(
            f"[{index}/{len(cases)}] "
            f"{case.id} | "
            f"Recall@5: {metrics[5][-1].recall:.2%} | "
            f"Latency: {latency:.3f}s"
        )

    # Aggregate evaluation results
    summaries = [
        evaluator.summarize(metrics[k])
        for k in K_VALUES
    ]

    print("\nRetrieval Evaluation")
    print("-" * 65)

    print(
        f"{'K':<5}"
        f"{'Precision':<15}"
        f"{'Recall':<15}"
        f"{'MRR':<15}"
        f"{'Hit Rate':<15}"
    )

    for summary in summaries:
        print(
            f"{summary.k:<5}"
            f"{summary.mean_precision:<15.2%}"
            f"{summary.mean_recall:<15.2%}"
            f"{summary.mrr:<15.4f}"
            f"{summary.hit_rate:<15.2%}"
        )

    print("-" * 65)

    print(f"Queries evaluated: {len(cases)}")
    print(
        f"Average search latency: "
        f"{sum(latencies) / len(latencies):.3f}s"
    )
    print(f"Total evaluation time: {perf_counter() - start:.3f}s")

    # Identify retrieval failures
    print("\nQueries with no relevant results at K=5:")

    failures = [
        metric for metric in metrics[5]
        if metric.hit == 0
    ]

    for failure in failures:
        case = next(
            case for case in cases
            if case.id == failure.case_id
        )

        print(f"{case.id}: {case.query}")

    if not failures:
        print("None")

    return summaries


if __name__ == "__main__":
    run_retrieval_evaluation()