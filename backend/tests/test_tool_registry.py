import pytest

from pydantic import BaseModel, ConfigDict, ValidationError

from backend.app.agent.models import Tool
from backend.app.agent.registry import ToolRegistry


class AddArguments(BaseModel):
    model_config = ConfigDict(
        extra="forbid",
        strict=True
    )

    a: int
    b: int


def add(a: int, b: int) -> int:
    return a + b


@pytest.fixture
def registry():
    registry = ToolRegistry()

    registry.register(
        Tool(
            name="add",
            description="Add two integers",
            parameters=AddArguments,
            handler=add
        )
    )

    return registry


def test_execute_tool(registry):
    assert registry.execute(
        "add", {"a": 2, "b": 3}
    ) == 5


def test_unknown_tool(registry):
    with pytest.raises(ValueError):
        registry.execute("unknown", {})


def test_invalid_arguments(registry):
    with pytest.raises(ValidationError):
        registry.execute(
            "add", {"a": "hello", "b": 3}
        )


def test_missing_arguments(registry):
    with pytest.raises(ValidationError):
        registry.execute("add", {"a": 2})


def test_duplicate_registration(registry):
    with pytest.raises(ValueError):
        registry.register(
            Tool(
                name="add",
                description="Duplicate tool",
                parameters=AddArguments,
                handler=add
            )
        )


def test_tool_schema(registry):
    schemas = registry.get_schemas()

    assert len(schemas) == 1
    assert schemas[0]["type"] == "function"
    assert schemas[0]["function"]["name"] == "add"


def test_extra_arguments(registry):
    with pytest.raises(ValidationError):
        registry.execute(
            "add", {"a": 2, "b": 3, "c": 4}
        )