from ..indexing.indexer import index_repository
from ..embeddings.service import EmbeddingService
from ..storage.vector_repository import VectorRepository
from ..caching.service import CacheService
from ..caching.keys import generate_cache_key
from ..caching.version_provider import RepositoryVersionProvider
from ..caching.serializers import (
    serialize_search,
    deserialize_search
)
from .models import EmbeddedChunk, SearchResult


class PersistentSearchEngine:

    CACHE_TTL = 600

    def __init__(
        self,
        embedding_service: EmbeddingService,
        repository: VectorRepository,
        cache: CacheService | None = None,
        version_provider: RepositoryVersionProvider | None = None
    ):
        self.embedding_service = embedding_service
        self.repository = repository
        self.cache = cache
        self.version_provider = version_provider

    def index(self, repo_path: str) -> int:

        # Extract code chunks
        chunks = index_repository(repo_path)

        # Generate embeddings
        embeddings = self.embedding_service.embed_batch(
            [chunk.code for chunk in chunks]
        )

        # Associate chunks with embeddings
        embedded_chunks = [
            EmbeddedChunk(chunk, embedding)
            for chunk, embedding in zip(chunks, embeddings)
        ]

        return self.repository.save_chunks(embedded_chunks)

    def get_version(self) -> str | None:

        if self.version_provider is None:
            return None

        return self.version_provider.get_version()

    def _cache_key(
        self,
        query: str,
        top_k: int,
        version: str
    ) -> str:

        return generate_cache_key(
            "search",
            repository=self.version_provider.repo_path,
            version=version,
            model=self.embedding_service.model_name,
            dimensions=self.embedding_service.dimensions,
            metric="cosine",
            query=query,
            top_k=top_k
        )

    def search(
        self,
        query: str,
        top_k: int = 5
    ) -> list[SearchResult]:

        if not query.strip():
            raise ValueError("Query cannot be empty")

        if top_k <= 0:
            raise ValueError("top_k must be positive")

        key = None
        version = None

        # Check the versioned search cache
        if self.cache is not None and self.cache.enabled:

            version = self.get_version()

            if version is not None:

                key = self._cache_key(query, top_k, version)
                cached = self.cache.get(key)

                if isinstance(cached, list):

                    try:
                        results = deserialize_search(cached)

                        # Recheck the indexed version
                        if self.get_version() == version:
                            return results

                    except (TypeError, KeyError, ValueError):
                        self.cache.delete(key)

        # Execute the original search pipeline
        query_embedding = self.embedding_service.embed(query)

        results = self.repository.search(
            query_embedding,
            top_k
        )

        # Cache only if the indexed version is unchanged
        if key is not None and self.get_version() == version:

            self.cache.set(
                key,
                serialize_search(results),
                ttl=self.CACHE_TTL
            )

        return results