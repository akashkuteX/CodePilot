from dataclasses import asdict

from ..indexing.models import CodeChunk
from ..retrieval.models import SearchResult
from ..rag.models import RAGResponse
from ..rag.context_models import Source
from ..rag.citation_validator import CitationReport


def serialize_search(
    results: list[SearchResult]
) -> list[dict]:

    # Convert nested dataclasses into dictionaries
    return [asdict(result) for result in results]


def deserialize_search(
    data: list[dict]
) -> list[SearchResult]:

    # Restore retrieval scores and search mode
    return [
        SearchResult(
            chunk=CodeChunk(**item["chunk"]),
            score=item["score"],
            semantic_score=item.get("semantic_score"),
            lexical_score=item.get("lexical_score"),
            search_mode=item.get("search_mode", "semantic")
        )
        for item in data
    ]

def serialize_rag(response: RAGResponse) -> dict:

    return asdict(response)


def deserialize_rag(data: dict) -> RAGResponse:

    payload = dict(data)

    # Reconstruct source objects
    payload["sources"] = [
        Source(**source)
        for source in payload["sources"]
    ]

    # Reconstruct citation report
    payload["citations"] = CitationReport(
        **payload["citations"]
    )

    return RAGResponse(**payload)