from dataclasses import dataclass

from ..indexing.models import CodeChunk
from .models import SearchResult


@dataclass
class FusedSearchResult:
    chunk: CodeChunk
    score: float
    semantic_score: float | None = None
    lexical_score: float | None = None


def reciprocal_rank_fusion(
    semantic_results: list[SearchResult],
    lexical_results: list[SearchResult],
    top_k: int = 5,
    rank_constant: int = 60
) -> list[FusedSearchResult]:

    if top_k <= 0:
        raise ValueError("top_k must be positive")

    if rank_constant <= 0:
        raise ValueError("rank_constant must be positive")

    fused: dict[str, FusedSearchResult] = {}

    # Combine independent retrieval rankings
    for source, results in (
        ("semantic", semantic_results),
        ("lexical", lexical_results)
    ):
        seen = set()

        for rank, result in enumerate(results, start=1):
            chunk_id = result.chunk.chunk_id

            # Prevent duplicate contributions
            if chunk_id in seen:
                continue

            seen.add(chunk_id)

            if chunk_id not in fused:
                fused[chunk_id] = FusedSearchResult(
                    chunk=result.chunk,
                    score=0.0
                )

            item = fused[chunk_id]

            # Accumulate reciprocal rank
            item.score += 1 / (rank_constant + rank)

            # Preserve original retrieval scores
            if source == "semantic":
                item.semantic_score = result.score
            else:
                item.lexical_score = result.score

    # Sort by fused score with deterministic tie-breaking
    ranked = sorted(
        fused.values(),
        key=lambda item: (-item.score, item.chunk.chunk_id)
    )

    return ranked[:top_k]