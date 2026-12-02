import json
import time

from .models import AgentResponse, ToolExecution
from .prompts import AGENT_SYSTEM_PROMPT
from .registry import ToolRegistry
from .service import AgentLLMService


class AgentEngine:

    MAX_ITERATIONS = 5
    MAX_TOOL_CALLS = 8
    MAX_TOOL_RESULT_CHARS = 2500
    MAX_HISTORY_CHARS = 7000

    def __init__(
        self,
        registry: ToolRegistry,
        llm_service: AgentLLMService
    ):
        self.registry = registry
        self.llm_service = llm_service

    # Execute a multi-step agent request
    def run(self, query: str) -> AgentResponse:

        if not query.strip():
            raise ValueError("Query cannot be empty.")

        start = time.perf_counter()

        messages = [
            {
                "role": "system",
                "content": AGENT_SYSTEM_PROMPT
            },
            {
                "role": "user",
                "content": query
            }
        ]

        schemas = self.registry.get_schemas()
        executions = []

        def finish(answer, iterations, completed):
            return AgentResponse(
                answer=answer,
                iterations=iterations,
                tool_calls=executions,
                total_latency=time.perf_counter() - start,
                completed=completed
            )

        for iteration in range(1, self.MAX_ITERATIONS + 1):

            # Stop before conversation grows too large
            history = json.dumps(messages)

            if len(history) > self.MAX_HISTORY_CHARS:
                return finish(
                    "Context budget reached. "
                    "Investigation is incomplete.",
                    iteration - 1,
                    False
                )

            # Ask the model to choose its next action
            message = self.llm_service.chat(
                messages,
                schemas
            )

            messages.append(message)

            tool_calls = message.get("tool_calls") or []

            # Return when no more tools are requested
            if not tool_calls:
                answer = message.get("content") or ""

                return finish(
                    answer or "No answer generated.",
                    iteration,
                    bool(answer.strip())
                )

            for call in tool_calls:

                if len(executions) >= self.MAX_TOOL_CALLS:
                    return finish(
                        "Tool call limit reached. "
                        "Investigation is incomplete.",
                        iteration,
                        False
                    )

                function = call.get("function", {})
                name = function.get("name", "")
                arguments = function.get("arguments", {})

                tool_start = time.perf_counter()

                try:
                    # Validate and execute registered tool
                    result = self.registry.execute(
                        name,
                        arguments
                    )

                    output = json.dumps(
                        result,
                        ensure_ascii=False
                    )

                    success = True

                except Exception:
                    output = json.dumps({
                        "error": "Tool execution failed. "
                                 "Check tool name and arguments."
                    })

                    success = False

                executions.append(
                    ToolExecution(
                        name=name,
                        arguments=arguments,
                        success=success,
                        latency=time.perf_counter() - tool_start
                    )
                )

                # Bound the tool response size
                if len(output) > self.MAX_TOOL_RESULT_CHARS:
                    output = json.dumps({
                        "truncated": True,
                        "preview": output[
                            :self.MAX_TOOL_RESULT_CHARS - 200
                        ]
                    })

                # Return tool evidence to the model
                messages.append({
                    "role": "tool",
                    "tool_name": name,
                    "content": output
                })

        return finish(
            "Maximum agent iterations reached. "
            "Investigation is incomplete.",
            self.MAX_ITERATIONS,
            False
        )