import json
from unittest.mock import MagicMock

import pytest
from pydantic import ValidationError

from backend.app.evaluation.models import EvaluationCase
from backend.app.evaluation.dataset_loader import (
    load_dataset,
    validate_index
)


@pytest.fixture
def sample_case():
    # Create synthetic ground truth
    return {
        "id": "test_001",
        "category": "test",
        "query": "How does the example work?",
        "relevant_chunks": [
            {
                "file_path": "example.py",
                "symbol_name": "example"
            }
        ],
        "expected_facts": ["Returns a value"],
        "answerable": True
    }


def test_load_default_dataset():
    cases = load_dataset()

    assert len(cases) == 30
    assert sum(case.answerable for case in cases) == 27
    assert sum(not case.answerable for case in cases) == 3


def test_unique_evaluation_ids():
    cases = load_dataset()
    ids = [case.id for case in cases]

    assert len(ids) == len(set(ids))


def test_empty_dataset(tmp_path):
    path = tmp_path / "dataset.json"
    path.write_text("[]", encoding="utf-8")

    with pytest.raises(ValueError, match="empty"):
        load_dataset(path)


def test_duplicate_ids(tmp_path, sample_case):
    path = tmp_path / "dataset.json"

    path.write_text(
        json.dumps([sample_case, sample_case]),
        encoding="utf-8"
    )

    with pytest.raises(ValueError, match="Duplicate evaluation IDs"):
        load_dataset(path)


def test_answerable_requires_chunks(sample_case):
    sample_case["relevant_chunks"] = []

    with pytest.raises(ValidationError):
        EvaluationCase.model_validate(sample_case)


def test_answerable_requires_facts(sample_case):
    sample_case["expected_facts"] = []

    with pytest.raises(ValidationError):
        EvaluationCase.model_validate(sample_case)


def test_duplicate_relevant_chunks(sample_case):
    sample_case["relevant_chunks"] *= 2

    with pytest.raises(ValidationError):
        EvaluationCase.model_validate(sample_case)


def test_unanswerable_case(sample_case):
    sample_case["answerable"] = False
    sample_case["relevant_chunks"] = []
    sample_case["expected_facts"] = []

    case = EvaluationCase.model_validate(sample_case)

    assert not case.answerable


@pytest.mark.parametrize("exists", [True, False])
def test_validate_index(monkeypatch, sample_case, exists):
    connection = MagicMock()

    cursor = (
        connection.__enter__.return_value
        .cursor.return_value.__enter__.return_value
    )

    cursor.fetchall.return_value = (
        [("example.py", "example")] if exists else []
    )

    monkeypatch.setattr(
        "backend.app.evaluation.dataset_loader.get_connection",
        lambda: connection
    )

    case = EvaluationCase.model_validate(sample_case)
    missing = validate_index([case])

    if exists:
        assert missing == []
    else:
        assert len(missing) == 1
        assert missing[0]["case_id"] == "test_001"
        assert missing[0]["symbol_name"] == "example"