import pytest

from backend.app.indexing.models import CodeChunk
from backend.app.retrieval.models import SearchResult
from backend.app.retrieval.fusion import reciprocal_rank_fusion


def make_result(chunk_id, score=0.8):
    return SearchResult(
        chunk=CodeChunk(
            chunk_id=chunk_id,
            file_path="example.py",
            symbol_name=chunk_id,
            chunk_type="function",
            start_line=1,
            end_line=3,
            code="def example(): pass",
            content_hash="hash"
        ),
        score=score
    )


def test_combined_ranking():
    semantic = [
        make_result("A"),
        make_result("B"),
        make_result("C")
    ]

    lexical = [
        make_result("C"),
        make_result("A"),
        make_result("D")
    ]

    results = reciprocal_rank_fusion(semantic, lexical)

    assert [r.chunk.chunk_id for r in results] == [
        "A", "C", "B", "D"
    ]


def test_rrf_score():
    results = reciprocal_rank_fusion(
        [make_result("A")],
        [make_result("A")]
    )

    assert results[0].score == pytest.approx(2 / 61)


def test_preserves_original_scores():
    results = reciprocal_rank_fusion(
        [make_result("A", 0.85)],
        [make_result("A", 0.45)]
    )

    assert results[0].semantic_score == 0.85
    assert results[0].lexical_score == 0.45


def test_semantic_only():
    results = reciprocal_rank_fusion(
        [make_result("A")],
        []
    )

    assert len(results) == 1
    assert results[0].lexical_score is None


def test_lexical_only():
    results = reciprocal_rank_fusion(
        [],
        [make_result("A")]
    )

    assert len(results) == 1
    assert results[0].semantic_score is None


def test_empty_results():
    assert reciprocal_rank_fusion([], []) == []


def test_top_k():
    results = reciprocal_rank_fusion(
        [make_result("A"), make_result("B")],
        [make_result("C")],
        top_k=2
    )

    assert len(results) == 2


def test_duplicate_chunks():
    results = reciprocal_rank_fusion(
        [make_result("A"), make_result("A")],
        [make_result("A")]
    )

    assert len(results) == 1
    assert results[0].score == pytest.approx(2 / 61)


def test_deterministic_tie_breaking():
    results = reciprocal_rank_fusion(
        [make_result("B")],
        [make_result("A")]
    )

    assert results[0].chunk.chunk_id == "A"


@pytest.mark.parametrize("top_k", [0, -1])
def test_invalid_top_k(top_k):
    with pytest.raises(ValueError):
        reciprocal_rank_fusion([], [], top_k=top_k)


@pytest.mark.parametrize("constant", [0, -1])
def test_invalid_rank_constant(constant):
    with pytest.raises(ValueError):
        reciprocal_rank_fusion(
            [], [], rank_constant=constant
        )