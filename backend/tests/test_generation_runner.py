import json
from unittest.mock import MagicMock

import httpx
import pytest

from backend.app.evaluation import generation_runner
from backend.app.evaluation.models import EvaluationCase


@pytest.fixture
def setup_runner(monkeypatch, tmp_path):
    case = EvaluationCase(
        id="test_001",
        category="test",
        query="Example question",
        answerable=False,
        relevant_chunks=[],
        expected_facts=[]
    )

    output = tmp_path / "results.json"

    monkeypatch.setattr(
        generation_runner, "OUTPUT_PATH", output
    )

    monkeypatch.setattr(
        generation_runner, "load_dataset", lambda: [case]
    )

    monkeypatch.setattr(
        generation_runner, "validate_index", lambda cases: []
    )

    monkeypatch.setenv(
        "CODEPILOT_API_KEY", "test-key"
    )

    client = MagicMock()

    monkeypatch.setattr(
        generation_runner.httpx,
        "Client",
        lambda **kwargs: client
    )

    return client.__enter__.return_value, output


def test_save_results(setup_runner):
    _, output = setup_runner

    records = [{"case_id": "test_001"}]

    generation_runner.save_results(records)

    assert json.loads(
        output.read_text(encoding="utf-8")
    ) == records


def test_successful_request(setup_runner):
    client, output = setup_runner

    client.post.return_value.json.return_value = {
        "answer": "Example answer"
    }

    results = generation_runner.run_generation_evaluation()

    assert len(results) == 1
    assert results[0]["status"] == "success"
    assert results[0]["response"]["answer"] == "Example answer"
    assert output.exists()


def test_connection_failure(setup_runner):
    client, output = setup_runner

    client.post.side_effect = httpx.ConnectError(
        "Connection failed"
    )

    results = generation_runner.run_generation_evaluation()

    assert results[0]["status"] == "failed"
    assert results[0]["error"] == "ConnectError"
    assert output.exists()


def test_http_failure(setup_runner):
    client, _ = setup_runner

    request = httpx.Request(
        "POST", "http://localhost:8000/chat"
    )

    response = httpx.Response(
        429, request=request
    )

    client.post.return_value = response

    results = generation_runner.run_generation_evaluation()

    assert results[0]["status"] == "failed"
    assert results[0]["status_code"] == 429


def test_missing_api_key(setup_runner, monkeypatch):
    monkeypatch.delenv("CODEPILOT_API_KEY")

    with pytest.raises(RuntimeError, match="API key"):
        generation_runner.run_generation_evaluation()


def test_missing_ground_truth(setup_runner, monkeypatch):
    monkeypatch.setattr(
        generation_runner,
        "validate_index",
        lambda cases: [{"symbol_name": "missing"}]
    )

    with pytest.raises(RuntimeError, match="Missing ground truth"):
        generation_runner.run_generation_evaluation()