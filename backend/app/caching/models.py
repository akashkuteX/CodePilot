from dataclasses import dataclass


@dataclass(frozen=True)
class CacheStats:
    hits: int
    misses: int
    errors: int

    @property
    def hit_rate(self) -> float:

        total = self.hits + self.misses

        return self.hits / total if total else 0.0