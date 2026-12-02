from typing import Any

from .models import Tool


class ToolRegistry:

    def __init__(self):
        self._tools: dict[str, Tool] = {}

    # Register an available tool
    def register(self, tool: Tool) -> None:
        if tool.name in self._tools:
            raise ValueError(
                f"Tool already registered: {tool.name}"
            )

        self._tools[tool.name] = tool

    # Return schemas for the LLM
    def get_schemas(self) -> list[dict]:
        return [
            tool.to_schema()
            for tool in self._tools.values()
        ]

    # Validate arguments and execute a registered tool
    def execute(
        self,
        name: str,
        arguments: dict
    ) -> Any:

        if name not in self._tools:
            raise ValueError(f"Unknown tool: {name}")

        tool = self._tools[name]

        validated = tool.parameters.model_validate(
            arguments
        )

        return tool.handler(
            **validated.model_dump()
        )