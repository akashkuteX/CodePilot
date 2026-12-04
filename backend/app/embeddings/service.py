import math

from sentence_transformers import SentenceTransformer

from backend.app.caching.keys import generate_cache_key
from backend.app.caching.service import CacheService


class EmbeddingService:

    CACHE_TTL = 86400

    def __init__(
        self,
        model_name: str = "all-MiniLM-L6-v2",
        cache: CacheService | None = None
    ):

        self.model_name = model_name
        self.model = SentenceTransformer(model_name)
        self.dimensions = (
            self.model.get_sentence_embedding_dimension()
        )

        self.cache = cache

    def _cache_key(self, text: str) -> str:

        # Include embedding configuration in the key
        return generate_cache_key(
            "embedding",
            model=self.model_name,
            dimensions=self.dimensions,
            normalized=True,
            text=text
        )

    def _valid_embedding(self, value) -> bool:

        # Validate cached vector structure
        return (
            isinstance(value, list)
            and len(value) == self.dimensions
            and all(
                type(item) in (int, float)
                and math.isfinite(item)
                for item in value
            )
        )

    def embed(self, text: str) -> list[float]:

        key = self._cache_key(text)

        # Check cache before model inference
        if self.cache is not None:

            cached = self.cache.get(key)

            if self._valid_embedding(cached):
                return cached

        # Generate embedding on cache miss
        embedding = self.model.encode(
            text,
            normalize_embeddings=True
        ).tolist()

        # Store generated embedding
        if self.cache is not None:

            self.cache.set(
                key,
                embedding,
                ttl=self.CACHE_TTL
            )

        return embedding

    def embed_batch(
        self,
        texts: list[str]
    ) -> list[list[float]]:

        # Preserve existing batch indexing behavior
        return self.model.encode(
            texts,
            batch_size=32,
            normalize_embeddings=True
        ).tolist()