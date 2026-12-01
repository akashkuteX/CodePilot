from dataclasses import dataclass


@dataclass
class CompletionResult:
    completion: str
    total_latency: float
    generation_latency: float
    generated_tokens: int