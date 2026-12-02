import os

import httpx


class AgentLLMService:

    def __init__(self):
        self.model = os.getenv(
            "OLLAMA_AGENT_MODEL",
            "qwen3:1.7b"
        )

        self.base_url = os.getenv(
            "OLLAMA_BASE_URL",
            "http://localhost:11434"
        )

        self.client = httpx.Client(
            base_url=self.base_url,
            timeout=120,
            trust_env=False
        )

    # Request an agent decision from Ollama
    def chat(
        self,
        messages: list[dict],
        tools: list[dict]
    ) -> dict:

        payload = {
            "model": self.model,
            "messages": messages,
            "tools": tools,
            "stream": False,
            "think": False,
            "keep_alive": "10m",
            "options": {
                "temperature": 0,
                "num_ctx": 4096,
                "num_predict": 512
            }
        }

        try:
            response = self.client.post(
                "/api/chat",
                json=payload
            )

            response.raise_for_status()

            message = response.json()["message"]

            if not isinstance(message, dict):
                raise RuntimeError(
                    "Invalid agent model response."
                )

            return message

        except httpx.TimeoutException as exc:
            raise RuntimeError(
                "Agent model request timed out."
            ) from exc

        except httpx.HTTPError as exc:
            raise RuntimeError(
                "Agent model unavailable."
            ) from exc

        except (KeyError, ValueError) as exc:
            raise RuntimeError(
                "Invalid agent model response."
            ) from exc

    # Release HTTP resources
    def close(self):
        self.client.close()