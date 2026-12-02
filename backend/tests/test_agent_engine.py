from unittest.mock import Mock

import pytest

from backend.app.agent.engine import AgentEngine


@pytest.fixture
def engine():
    registry = Mock()
    registry.get_schemas.return_value = []

    llm = Mock()

    return AgentEngine(registry, llm)


# Construct a simulated model tool call
def tool_message(name="read_file", arguments=None):
    return {
        "role": "assistant",
        "content": "",
        "tool_calls": [
            {
                "function": {
                    "name": name,
                    "arguments": arguments or {
                        "file_path": "main.py"
                    }
                }
            }
        ]
    }


def test_direct_answer(engine):
    engine.llm_service.chat.return_value = {
        "role": "assistant",
        "content": "Hello!"
    }

    result = engine.run("Hello")

    assert result.answer == "Hello!"
    assert result.iterations == 1
    assert result.completed is True
    assert len(result.tool_calls) == 0


def test_successful_tool_execution(engine):
    engine.llm_service.chat.side_effect = [
        tool_message(),
        {
            "role": "assistant",
            "content": "The file defines main."
        }
    ]

    engine.registry.execute.return_value = {
        "content": "def main(): pass"
    }

    result = engine.run("Read main.py")

    assert result.completed is True
    assert result.iterations == 2
    assert len(result.tool_calls) == 1
    assert result.tool_calls[0].success is True

    engine.registry.execute.assert_called_once_with(
        "read_file",
        {"file_path": "main.py"}
    )


def test_tool_failure_recovery(engine):
    engine.llm_service.chat.side_effect = [
        tool_message(),
        {
            "role": "assistant",
            "content": "Unable to read the file."
        }
    ]

    engine.registry.execute.side_effect = ValueError(
        "Invalid path"
    )

    result = engine.run("Read main.py")

    assert result.iterations == 2
    assert result.tool_calls[0].success is False
    assert result.completed is True


def test_iteration_limit(engine):
    engine.MAX_ITERATIONS = 3

    engine.llm_service.chat.return_value = tool_message()
    engine.registry.execute.return_value = "Source code"

    result = engine.run("Read main.py")

    assert result.iterations == 3
    assert result.completed is False
    assert len(result.tool_calls) == 3


def test_tool_call_limit(engine):
    engine.MAX_TOOL_CALLS = 1

    engine.llm_service.chat.return_value = tool_message()
    engine.registry.execute.return_value = "Source code"

    result = engine.run("Read main.py")

    assert result.completed is False
    assert len(result.tool_calls) == 1
    assert "Tool call limit" in result.answer


def test_empty_query(engine):
    with pytest.raises(ValueError):
        engine.run("   ")


def test_context_limit(engine):
    engine.MAX_HISTORY_CHARS = 10

    result = engine.run("Read main.py")

    assert result.completed is False
    assert result.iterations == 0

    engine.llm_service.chat.assert_not_called()


def test_empty_model_response(engine):
    engine.llm_service.chat.return_value = {
        "role": "assistant",
        "content": ""
    }

    result = engine.run("Explain main.py")

    assert result.completed is False
    assert result.answer == "No answer generated."