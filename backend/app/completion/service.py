import os
import time
from threading import Lock

import httpx

from .prompts import build_fim_prompt
from .models import CompletionResult
from ..security.redaction import redact_secrets


class CompletionService:

    def __init__(self):
        self.base_url = os.getenv(
            "OLLAMA_BASE_URL",
            "http://localhost:11434"
        )

        self.model = os.getenv(
            "OLLAMA_COMPLETION_MODEL",
            "qwen2.5-coder:0.5b-base"
        )

        self.timeout = 30
        self.lock = Lock()

        # Reuse HTTP connections across requests
        self.client = httpx.Client(
            base_url=self.base_url,
            timeout=self.timeout,
            trust_env=False
        )

    def complete(
        self,
        prefix: str,
        suffix: str
    ) -> CompletionResult:

        start = time.perf_counter()

        # Sanitize surrounding editor content
        prefix = redact_secrets(prefix)
        suffix = redact_secrets(suffix)

        # Limit sanitized code context
        prefix = prefix[-3000:]
        suffix = suffix[:1000]

        prompt = build_fim_prompt(prefix, suffix)

        # Configure FIM inference
        payload = {
            "model": self.model,
            "prompt": prompt,
            "raw": True,
            "stream": False,
            "keep_alive": "10m",
            "options": {
                "temperature": 0.1,
                "num_predict": 32,
                "num_ctx": 2048,
                "stop": [
                    "<|endoftext|>",
                    "<|fim_pad|>",
                    "<|im_end|>",
                    "<|fim_prefix|>",
                    "<|fim_suffix|>",
                    "<|fim_middle|>"
                ]
            }
        }

        # Prevent concurrent completion requests
        if not self.lock.acquire(blocking=False):
            raise RuntimeError(
                "Completion service is busy."
            )

        try:
            # Send request using persistent HTTP client
            response = self.client.post(
                "/api/generate",
                json=payload
            )

            response.raise_for_status()
            data = response.json()

            # Calculate total backend latency
            total_latency = time.perf_counter() - start

            # Log inference performance
            print({
                "backend_ms": round(
                    total_latency * 1000, 2
                ),
                "ollama_ms": data.get(
                    "total_duration", 0
                ) / 1e6,
                "loading_ms": data.get(
                    "load_duration", 0
                ) / 1e6,
                "prompt_ms": data.get(
                    "prompt_eval_duration", 0
                ) / 1e6,
                "generation_ms": data.get(
                    "eval_duration", 0
                ) / 1e6
            })

            # Sanitize generated completion
            completion = redact_secrets(data["response"])

            # Return completion and performance metrics
            return CompletionResult(
                completion=completion,
                total_latency=total_latency,
                generation_latency=data.get(
                    "eval_duration", 0
                ) / 1e9,
                generated_tokens=data.get(
                    "eval_count", 0
                )
            )

        except httpx.TimeoutException as exc:
            raise RuntimeError(
                "Completion request timed out."
            ) from exc

        except httpx.HTTPError as exc:
            raise RuntimeError(
                "Completion model unavailable."
            ) from exc

        finally:
            # Release lock even if inference fails
            self.lock.release()

    def close(self):
        # Release persistent HTTP connections
        self.client.close()