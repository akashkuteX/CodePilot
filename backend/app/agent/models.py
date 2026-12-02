from dataclasses import dataclass
from typing import Any, Callable

from pydantic import BaseModel


@dataclass
class Tool:
    name: str
    description: str
    parameters: type[BaseModel]
    handler: Callable[..., Any]

    # Convert tool definition into Ollama schema
    def to_schema(self) -> dict:
        return {
            "type": "function",
            "function": {
                "name": self.name,
                "description": self.description,
                "parameters": self.parameters.model_json_schema()
            }
        }
@dataclass
class ToolExecution:
    name: str
    arguments: dict
    success: bool
    latency: float


@dataclass
class AgentResponse:
    answer: str
    iterations: int
    tool_calls: list[ToolExecution]
    total_latency: float
    completed: bool