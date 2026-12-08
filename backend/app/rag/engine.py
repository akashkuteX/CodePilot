from time import perf_counter

from ..retrieval.persistent_search import PersistentSearchEngine
from ..llm.service import LLMService
from ..caching.service import CacheService
from ..caching.keys import generate_cache_key
from ..caching.serializers import (
    serialize_rag,
    deserialize_rag
)
from .context_builder import ContextBuilder
from .citation_validator import CitationValidator
from .prompts import SYSTEM_PROMPT, build_prompt
from .models import RAGResponse


class RAGEngine:

    CACHE_TTL = 300

    def __init__(
        self,
        search_engine: PersistentSearchEngine,
        context_builder: ContextBuilder,
        llm_service: LLMService,
        min_similarity: float = 0.35,
        cache: CacheService | None = None
    ):
        self.search_engine = search_engine
        self.context_builder = context_builder
        self.llm_service = llm_service
        self.min_similarity = min_similarity
        self.citation_validator = CitationValidator()
        self.cache = cache

    def _cache_key(
        self,
        query: str,
        top_k: int,
        version: str
    ) -> str:

        return generate_cache_key(
            "rag",
            repository=(
                self.search_engine.version_provider.repo_path
            ),
            version=version,
            embedding_model=(
                self.search_engine.embedding_service.model_name
            ),
            embedding_dimensions=(
                self.search_engine.embedding_service.dimensions
            ),
            llm_model=self.llm_service.model,
            llm_endpoint=self.llm_service.base_url,
            context_window=self.llm_service.context_window,
            context_budget=self.context_builder.max_context_tokens,
            min_similarity=self.min_similarity,
            retrieval=self.search_engine.retrieval_config(),
            relevance_policy="semantic-or-lexical-v1",
            system_prompt=SYSTEM_PROMPT,
            prompt_template=build_prompt(
                "QUERY_PLACEHOLDER",
                "CONTEXT_PLACEHOLDER"
            ),
            temperature=0.2,
            num_predict=512,
            query=query,
            top_k=top_k
        )
    def _is_relevant(self, result) -> bool:

        # Preserve semantic-only filtering
        if result.search_mode == "semantic":
            return result.score >= self.min_similarity

        # Accept candidates with sufficient cosine similarity
        semantic_match = (
            result.semantic_score is not None
            and result.semantic_score >= self.min_similarity
        )

        # Accept candidates matched by lexical retrieval
        lexical_match = (
            result.lexical_score is not None
            and result.lexical_score > 0
        )

        return semantic_match or lexical_match
    def ask(
        self,
        query: str,
        top_k: int = 5
    ) -> RAGResponse:

        if not query.strip():
            raise ValueError("Query cannot be empty")

        if top_k <= 0:
            raise ValueError("top_k must be positive")

        start = perf_counter()

        key = None
        version = None

        # Check the RAG response cache
        if self.cache is not None and self.cache.enabled:

            version = self.search_engine.get_version()

            if version is not None:

                key = self._cache_key(query, top_k, version)
                cached = self.cache.get(key)

                if isinstance(cached, dict):

                    try:
                        response = deserialize_rag(cached)

                        if self.search_engine.get_version() == version:

                            # Report latency for the current request
                            response.retrieval_latency = 0.0
                            response.augmentation_latency = 0.0
                            response.generation_latency = 0.0
                            response.validation_latency = 0.0
                            response.total_latency = (
                                perf_counter() - start
                            )

                            return response

                    except (TypeError, KeyError, ValueError):
                        self.cache.delete(key)

        # Retrieve candidate chunks
        retrieval_start = perf_counter()

        results = self.search_engine.search(query, top_k)

        retrieval_latency = (
            perf_counter() - retrieval_start
        )

        # Filter and construct context
        augmentation_start = perf_counter()

        relevant = [
            result for result in results
            if self._is_relevant(result)
        ]

        built_context = self.context_builder.build(relevant)

        context = built_context.text
        sources = built_context.sources

        estimated_tokens = (
            self.context_builder.estimate_tokens(context)
        )

        prompt = (
            build_prompt(query, context)
            if context.strip()
            else None
        )

        augmentation_latency = (
            perf_counter() - augmentation_start
        )

        # Generate only when context is available
        generation_latency = 0.0

        if prompt is None:

            answer = (
                "Insufficient repository context "
                "to answer this question."
            )

        else:

            generation_start = perf_counter()

            answer = self.llm_service.generate(
                prompt=prompt,
                system_prompt=SYSTEM_PROMPT
            )

            generation_latency = (
                perf_counter() - generation_start
            )

        # Validate generated citations
        validation_start = perf_counter()

        citations = self.citation_validator.validate(
            answer,
            sources
        )

        validation_latency = (
            perf_counter() - validation_start
        )

        response = RAGResponse(
            answer=answer,
            context=context,
            sources=sources,
            citations=citations,
            retrieved_chunks=len(results),
            relevant_chunks=len(relevant),
            estimated_context_tokens=estimated_tokens,
            retrieval_latency=retrieval_latency,
            augmentation_latency=augmentation_latency,
            generation_latency=generation_latency,
            validation_latency=validation_latency,
            total_latency=0.0
        )

        # Cache grounded responses with valid citation references
        if (
            key is not None
            and context.strip()
            and citations.valid_citations
            and not citations.invalid_citations
            and self.search_engine.get_version() == version
        ):

            self.cache.set(
                key,
                serialize_rag(response),
                ttl=self.CACHE_TTL
            )

        response.total_latency = perf_counter() - start

        return response