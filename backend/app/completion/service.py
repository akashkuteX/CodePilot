import os
import time
from threading import Lock

import httpx

from .prompts import build_fim_prompt
from .models import CompletionResult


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

    def complete(
        self,
        prefix: str,
        suffix: str
    ) -> CompletionResult:

        start = time.perf_counter()

        # Preserve code closest to the cursor
        prefix = prefix[-3000:]
        suffix = suffix[:1000]

        prompt = build_fim_prompt(prefix, suffix)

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

        # Reject overlapping completion requests
        if not self.lock.acquire(blocking=False):
            raise RuntimeError("Completion service is busy.")

        try:
            response = httpx.post(
                f"{self.base_url}/api/generate",
                json=payload,
                timeout=self.timeout
            )

            response.raise_for_status()
            data = response.json()

            return CompletionResult(
                completion=data["response"],
                total_latency=time.perf_counter() - start,
                generation_latency=data.get(
                    "eval_duration", 0
                ) / 1e9,
                generated_tokens=data.get("eval_count", 0)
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
            self.lock.release()