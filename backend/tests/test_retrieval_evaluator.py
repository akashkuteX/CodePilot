from types import SimpleNamespace

import pytest

from backend.app.evaluation.models import EvaluationCase
from backend.app.evaluation.retrieval_evaluator import (
    RetrievalEvaluator
)


@pytest.fixture
def evaluator():
    return RetrievalEvaluator()


@pytest.fixture
def case():
    return EvaluationCase(
        id="test_001",
        category="test",
        query="Example query",
        relevant_chunks=[
            {
                "file_path": "example.py",
                "symbol_name": "first"
            },
            {
                "file_path": "example.py",
                "symbol_name": "second"
            }
        ],
        expected_facts=["Example fact"],
        answerable=True
    )


def make_result(symbol):
    # Simulate a retrieved chunk
    return SimpleNamespace(
        chunk=SimpleNamespace(
            file_path="example.py",
            symbol_name=symbol
        )
    )


def test_perfect_retrieval(evaluator, case):
    results = [
        make_result("first"),
        make_result("second")
    ]

    metrics = evaluator.evaluate(case, results, 2)

    assert metrics.precision == 1.0
    assert metrics.recall == 1.0
    assert metrics.reciprocal_rank == 1.0
    assert metrics.hit == 1


def test_partial_retrieval(evaluator, case):
    results = [
        make_result("irrelevant"),
        make_result("first"),
        make_result("other")
    ]

    metrics = evaluator.evaluate(case, results, 3)

    assert metrics.precision == pytest.approx(1 / 3)
    assert metrics.recall == 0.5
    assert metrics.reciprocal_rank == 0.5
    assert metrics.hit == 1


def test_no_relevant_results(evaluator, case):
    results = [make_result("irrelevant")]

    metrics = evaluator.evaluate(case, results, 1)

    assert metrics.precision == 0
    assert metrics.recall == 0
    assert metrics.reciprocal_rank == 0
    assert metrics.hit == 0


def test_empty_results(evaluator, case):
    metrics = evaluator.evaluate(case, [], 5)

    assert metrics.retrieved_count == 0
    assert metrics.precision == 0
    assert metrics.recall == 0
    assert metrics.hit == 0


def test_duplicate_results(evaluator, case):
    results = [
        make_result("first"),
        make_result("first")
    ]

    metrics = evaluator.evaluate(case, results, 2)

    assert metrics.matched_count == 1
    assert metrics.precision == 0.5
    assert metrics.recall == 0.5


def test_fewer_results_than_k(evaluator, case):
    results = [make_result("first")]

    metrics = evaluator.evaluate(case, results, 5)

    assert metrics.precision == 0.2
    assert metrics.recall == 0.5


def test_top_k_truncation(evaluator, case):
    results = [
        make_result("irrelevant"),
        make_result("first")
    ]

    metrics = evaluator.evaluate(case, results, 1)

    assert metrics.hit == 0
    assert metrics.retrieved_count == 1


@pytest.mark.parametrize("k", [0, -1])
def test_invalid_k(evaluator, case, k):
    with pytest.raises(ValueError):
        evaluator.evaluate(case, [], k)


def test_unanswerable_case(evaluator, case):
    case.answerable = False

    with pytest.raises(ValueError):
        evaluator.evaluate(case, [], 5)


def test_summary(evaluator, case):
    first = evaluator.evaluate(
        case,
        [make_result("first"), make_result("second")],
        2
    )

    second = evaluator.evaluate(case, [], 2)

    summary = evaluator.summarize([first, second])

    assert summary.total_cases == 2
    assert summary.mean_precision == 0.5
    assert summary.mean_recall == 0.5
    assert summary.mrr == 0.5
    assert summary.hit_rate == 0.5


def test_empty_summary(evaluator):
    with pytest.raises(ValueError):
        evaluator.summarize([])


def test_mixed_k_summary(evaluator, case):
    first = evaluator.evaluate(case, [], 3)
    second = evaluator.evaluate(case, [], 5)

    with pytest.raises(ValueError):
        evaluator.summarize([first, second])