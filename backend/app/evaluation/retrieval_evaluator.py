from statistics import mean

from backend.app.evaluation.models import (
    EvaluationCase,
    RetrievalMetrics,
    RetrievalSummary
)
from backend.app.retrieval.models import SearchResult


class RetrievalEvaluator:

    def evaluate(
        self,
        case: EvaluationCase,
        results: list[SearchResult],
        k: int
    ) -> RetrievalMetrics:

        if k <= 0:
            raise ValueError("K must be positive.")

        if not case.answerable:
            raise ValueError(
                "Retrieval metrics require an answerable case."
            )

        # Build ground truth identities
        relevant = {
            (chunk.file_path, chunk.symbol_name)
            for chunk in case.relevant_chunks
        }

        matched = set()
        reciprocal_rank = 0.0
        retrieved = results[:k]

        # Evaluate ranked search results
        for rank, result in enumerate(retrieved, start=1):
            identity = (
                result.chunk.file_path,
                result.chunk.symbol_name
            )

            if identity in relevant:
                matched.add(identity)

                # Record the first relevant result
                if reciprocal_rank == 0.0:
                    reciprocal_rank = 1 / rank

        matched_count = len(matched)

        return RetrievalMetrics(
            case_id=case.id,
            k=k,
            retrieved_count=len(retrieved),
            relevant_count=len(relevant),
            matched_count=matched_count,
            precision=matched_count / k,
            recall=matched_count / len(relevant),
            reciprocal_rank=reciprocal_rank,
            hit=int(matched_count > 0)
        )

    def summarize(
        self,
        metrics: list[RetrievalMetrics]
    ) -> RetrievalSummary:

        if not metrics:
            raise ValueError("No metrics to summarize.")

        k = metrics[0].k

        # Prevent aggregation across different K values
        if any(metric.k != k for metric in metrics):
            raise ValueError("Metrics must use the same K.")

        return RetrievalSummary(
            k=k,
            total_cases=len(metrics),
            mean_precision=mean(
                metric.precision for metric in metrics
            ),
            mean_recall=mean(
                metric.recall for metric in metrics
            ),
            mrr=mean(
                metric.reciprocal_rank for metric in metrics
            ),
            hit_rate=mean(
                metric.hit for metric in metrics
            )
        )