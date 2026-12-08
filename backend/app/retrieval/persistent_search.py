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
from .fusion import reciprocal_rank_fusion


class PersistentSearchEngine:

    CACHE_TTL = 600
    CANDIDATE_MULTIPLIER = 4
    MIN_CANDIDATES = 20
    RRF_CONSTANT = 60

    def __init__(
        self,
        embedding_service: EmbeddingService,
        repository: VectorRepository,
        cache: CacheService | None = None,
        version_provider: RepositoryVersionProvider | None = None,
        search_mode: str = "semantic"
    ):
        if search_mode not in {"semantic", "hybrid"}:
            raise ValueError("Invalid search mode")

        self.embedding_service = embedding_service
        self.repository = repository
        self.cache = cache
        self.version_provider = version_provider
        self.search_mode = search_mode

    def retrieval_config(self) -> dict:

        # Identify the active retrieval configuration
        return {
            "mode": self.search_mode,
            "version": 1,
            "candidate_multiplier": self.CANDIDATE_MULTIPLIER,
            "min_candidates": self.MIN_CANDIDATES,
            "rrf_constant": self.RRF_CONSTANT
        }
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
            retrieval=self.retrieval_config(),
            query=query,
            top_k=top_k
        )

    def _hybrid_search(
        self,
        query: str,
        query_embedding: list[float],
        top_k: int
    ) -> list[SearchResult]:

        # Retrieve a wider candidate pool
        candidate_k = max(
            self.MIN_CANDIDATES,
            top_k * self.CANDIDATE_MULTIPLIER
        )

        semantic = self.repository.search(
            query_embedding,
            candidate_k
        )

        lexical = self.repository.lexical_search(
            query,
            candidate_k
        )

        # Fuse independent retrieval rankings
        fused = reciprocal_rank_fusion(
            semantic,
            lexical,
            top_k=top_k,
            rank_constant=self.RRF_CONSTANT
        )

        return [
            SearchResult(
                chunk=result.chunk,
                score=result.score,
                semantic_score=result.semantic_score,
                lexical_score=result.lexical_score,
                search_mode="hybrid"
            )
            for result in fused
        ]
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

                        if self.get_version() == version:
                            return results

                    except (TypeError, KeyError, ValueError):
                        self.cache.delete(key)

        # Generate query embedding on cache miss
        query_embedding = self.embedding_service.embed(query)

        # Execute the configured retrieval strategy
        if self.search_mode == "hybrid":
            results = self._hybrid_search(
                query,
                query_embedding,
                top_k
            )
        else:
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