from contextlib import asynccontextmanager
from dataclasses import asdict
from pathlib import Path

from fastapi import FastAPI, Depends, HTTPException
from psycopg import OperationalError

from backend.app.embeddings.service import EmbeddingService
from backend.app.storage.vector_repository import VectorRepository
from backend.app.storage.snapshot_repository import SnapshotRepository
from backend.app.retrieval.persistent_search import PersistentSearchEngine
from backend.app.indexing.incremental_indexer import IncrementalIndexer
from backend.app.rag.engine import RAGEngine
from backend.app.rag.context_builder import ContextBuilder
from backend.app.llm.service import LLMService
from backend.app.completion.service import CompletionService

from backend.app.api.schemas import (
    HealthResponse,
    QueryRequest,
    IndexResponse,
    SearchResponse,
    SearchResultResponse,
    ChatResponse,
    SourceResponse,
    CitationResponse,
    MetricsResponse,
    CompletionRequest,
    CompletionResponse
)

from backend.app.api.dependencies import (
    get_search_engine,
    get_indexer,
    get_rag_engine,
    get_repo_path,
    get_completion_service
)

from backend.app.agent.engine import AgentEngine
from backend.app.agent.service import AgentLLMService
from backend.app.agent.tools import RepositoryTools

from backend.app.api.schemas import (
    AgentRequest,
    AgentAPIResponse
)

from backend.app.api.dependencies import get_agent_engine
from backend.app.caching.service import CacheService
from backend.app.caching.version_provider import (
    RepositoryVersionProvider
)
from redis.exceptions import RedisError

from backend.app.jobs.queue_service import QueueService
from backend.app.jobs.tasks import index_repository_job

from backend.app.api.schemas import (
    JobSubmissionResponse,
    JobStatusResponse,
)
import traceback

from backend.app.security.auth import get_configured_api_key

from backend.app.security.rate_limiter import RateLimiter
from backend.app.security.rate_limit_dependency import enforce_rate_limit
from fastapi.responses import JSONResponse
from backend.app.health.service import HealthService


# Application lifecycle
@asynccontextmanager
async def lifespan(app: FastAPI):
    get_configured_api_key()
    print("Initializing CodePilot services...")

    rate_limiter = RateLimiter()
    app.state.rate_limiter = rate_limiter
    cache_service = CacheService()

    embedding_service = EmbeddingService(
        cache=cache_service
    )

    vector_repository = VectorRepository()

    snapshot_repository = SnapshotRepository()

    repo_path = str(
        Path(__file__).resolve().parents[2]
    )

    version_provider = RepositoryVersionProvider(
        repo_path=repo_path,
        snapshot_repository=snapshot_repository
    )

    search_engine = PersistentSearchEngine(
        embedding_service=embedding_service,
        repository=vector_repository,
        cache=cache_service,
        version_provider=version_provider
    )

    indexer = IncrementalIndexer(
        embedding_service,
        vector_repository,
        snapshot_repository
    )

    rag_engine = RAGEngine(
        search_engine=search_engine,
        context_builder=ContextBuilder(),
        llm_service=LLMService(),
        cache=cache_service
    )

    app.state.cache_service = cache_service
    app.state.repo_path = repo_path

    completion_service = CompletionService()

    # Store shared dependencies
    app.state.search_engine = search_engine
    app.state.indexer = indexer
    app.state.rag_engine = rag_engine
    app.state.completion_service = completion_service

    app.state.repo_path = str(
        Path(__file__).resolve().parents[2]
    )
        # Initialize repository tools
    repository_tools = RepositoryTools(
        app.state.repo_path,
        search_engine
    )

    # Build the tool registry
    tool_registry = repository_tools.build_registry()

    # Initialize the agent model service
    agent_llm_service = AgentLLMService()

    # Initialize the agent engine
    agent_engine = AgentEngine(
        tool_registry,
        agent_llm_service
    )

    app.state.agent_engine = agent_engine

    print("CodePilot services initialized.")
    queue_service = QueueService()

    app.state.queue_service = queue_service
    try:
        yield

    finally:
        # Release persistent HTTP connections
        completion_service.close()
        cache_service.close()
        queue_service.close()

        del app.state.queue_service
        del app.state.cache_service
        del app.state.completion_service
        del app.state.search_engine
        del app.state.indexer
        del app.state.rag_engine
        del app.state.repo_path

        agent_llm_service.close()
        rate_limiter.close()

        del app.state.rate_limiter
        del app.state.agent_engine

        print("CodePilot services stopped.")


# Initialize FastAPI application
app = FastAPI(
    title="CodePilot API",
    description="Local-first AI coding assistant",
    version="0.1.0",
    lifespan=lifespan
)


# Health check endpoint
@app.get("/health", response_model=HealthResponse)
def health():
    return HealthResponse(status="healthy")

@app.get("/ready")
def readiness():
    result = HealthService().check_all()

    return JSONResponse(
        status_code=200 if result["status"] == "ready" else 503,
        content=result
    )


# Repository indexing endpoint
@app.post("/index", response_model=IndexResponse, dependencies=[Depends(enforce_rate_limit)])
def index_repository(
    indexer: IncrementalIndexer = Depends(get_indexer),
    repo_path: str = Depends(get_repo_path)
):
    try:
        result = indexer.index(repo_path)

        return IndexResponse(**asdict(result))

    except OperationalError as exc:
        raise HTTPException(
            status_code=503,
            detail="Database unavailable."
        ) from exc

    except RuntimeError as exc:
        if str(exc) == "Repository changed during indexing. Retry.":
            raise HTTPException(
                status_code=409,
                detail=str(exc)
            ) from exc

        raise HTTPException(
            status_code=500,
            detail="Indexing failed."
        ) from exc

    except Exception as exc:
        raise HTTPException(
            status_code=500,
            detail="Indexing failed."
        ) from exc


# Semantic search endpoint
@app.post("/search", response_model=SearchResponse, dependencies=[Depends(enforce_rate_limit)])
def search_repository(
    body: QueryRequest,
    engine: PersistentSearchEngine = Depends(get_search_engine)
):
    try:
        results = engine.search(
            body.query,
            body.top_k
        )

        return SearchResponse(
            results=[
                SearchResultResponse(
                    file_path=result.chunk.file_path,
                    symbol_name=result.chunk.symbol_name,
                    start_line=result.chunk.start_line,
                    end_line=result.chunk.end_line,
                    code=result.chunk.code,
                    score=result.score
                )
                for result in results
            ]
        )

    except OperationalError as exc:
        raise HTTPException(
            status_code=503,
            detail="Database unavailable."
        ) from exc

    except Exception as exc:
        raise HTTPException(
            status_code=500,
            detail="Semantic search failed."
        ) from exc


# RAG chat endpoint
@app.post("/chat", response_model=ChatResponse, dependencies=[Depends(enforce_rate_limit)])
def chat(
    body: QueryRequest,
    engine: RAGEngine = Depends(get_rag_engine)
):
    try:
        result = engine.ask(
            body.query,
            body.top_k
        )

        return ChatResponse(
            answer=result.answer,

            sources=[
                SourceResponse(
                    source_id=source.source_id,
                    file_path=source.file_path,
                    symbol_name=source.symbol_name,
                    start_line=source.start_line,
                    end_line=source.end_line
                )
                for source in result.sources
            ],

            citations=CitationResponse(
                valid_citations=result.citations.valid_citations,
                invalid_citations=result.citations.invalid_citations,
                has_citations=result.citations.has_citations
            ),

            metrics=MetricsResponse(
                retrieved_chunks=result.retrieved_chunks,
                relevant_chunks=result.relevant_chunks,
                estimated_context_tokens=result.estimated_context_tokens,
                retrieval_latency=result.retrieval_latency,
                augmentation_latency=result.augmentation_latency,
                generation_latency=result.generation_latency,
                validation_latency=result.validation_latency,
                total_latency=result.total_latency
            )
        )

    except OperationalError as exc:
        raise HTTPException(
            status_code=503,
            detail="Database unavailable."
        ) from exc

    except RuntimeError as exc:
        traceback.print_exc()

        raise HTTPException(
            status_code=503,
            detail="AI service unavailable."
        ) from exc

    except Exception as exc:
        traceback.print_exc()

        raise HTTPException(
            status_code=500,
            detail="Chat request failed."
        ) from exc


# FIM code completion endpoint
@app.post("/complete", response_model=CompletionResponse, dependencies=[Depends(enforce_rate_limit)])
def complete_code(
    body: CompletionRequest,
    service: CompletionService = Depends(get_completion_service)
):
    try:
        result = service.complete(
            prefix=body.prefix,
            suffix=body.suffix
        )

        return CompletionResponse(
            completion=result.completion,
            total_latency=result.total_latency,
            generation_latency=result.generation_latency,
            generated_tokens=result.generated_tokens
        )

    except RuntimeError as exc:

        # Handle concurrent completion requests
        if str(exc) == "Completion service is busy.":
            raise HTTPException(
                status_code=429,
                detail=str(exc)
            ) from exc

        raise HTTPException(
            status_code=503,
            detail="Completion service unavailable."
        ) from exc

    except Exception as exc:
        raise HTTPException(
            status_code=500,
            detail="Code completion failed."
        ) from exc

@app.post(
    "/agent",
    response_model=AgentAPIResponse,
    dependencies=[Depends(enforce_rate_limit)]
)
def run_agent(
    body: AgentRequest,
    engine: AgentEngine = Depends(get_agent_engine)
):
    try:
        result = engine.run(body.query)

        return AgentAPIResponse(
            **asdict(result)
        )

    except OperationalError as exc:
        raise HTTPException(
            status_code=503,
            detail="Database unavailable."
        ) from exc

    except RuntimeError as exc:
        raise HTTPException(
            status_code=503,
            detail="Agent service unavailable."
        ) from exc

    except Exception as exc:
        raise HTTPException(
            status_code=500,
            detail="Agent execution failed."
        ) from exc

@app.post(
    "/index/async",
    response_model=JobSubmissionResponse,
    status_code=202, dependencies=[Depends(enforce_rate_limit)]
)
def submit_indexing_job():

    queue_service = app.state.queue_service

    try:

        # Submit indexing without waiting for execution
        job = queue_service.enqueue(
            index_repository_job,
            app.state.repo_path,
        )

        return JobSubmissionResponse(
            job_id=job.id,
            status="queued",
        )

    except RedisError as exc:

        raise HTTPException(
            status_code=503,
            detail="Indexing queue is unavailable.",
        ) from exc

@app.get(
    "/jobs/{job_id}",
    response_model=JobStatusResponse, dependencies=[Depends(enforce_rate_limit)]
)
def get_job_status(job_id: str):

    queue_service = app.state.queue_service

    try:

        # Retrieve the current job state
        details = queue_service.get_job_details(job_id)

        if details is None:
            raise HTTPException(
                status_code=404,
                detail="Job not found or expired.",
            )

        return JobStatusResponse(**details)

    except RedisError as exc:

        raise HTTPException(
            status_code=503,
            detail="Indexing queue is unavailable.",
        ) from exc