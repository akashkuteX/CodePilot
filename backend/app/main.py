from contextlib import asynccontextmanager
from pathlib import Path
from fastapi import FastAPI, Depends, HTTPException
from dataclasses import asdict
from psycopg import OperationalError
import logging

from .embeddings.service import EmbeddingService
from .storage.vector_repository import VectorRepository
from .storage.snapshot_repository import SnapshotRepository
from .retrieval.persistent_search import PersistentSearchEngine
from .indexing.incremental_indexer import IncrementalIndexer
from .rag.context_builder import ContextBuilder
from .rag.engine import RAGEngine
from .llm.service import LLMService
from .api.schemas import (
    HealthResponse,
    QueryRequest,
    IndexResponse,
    SearchResponse,
    SearchResultResponse,
    ChatResponse,
    SourceResponse,
    CitationResponse,
    MetricsResponse
)

from .api.dependencies import (
    get_indexer,
    get_repo_path,
    get_search_engine,
    get_rag_engine
)
from backend.app.completion.service import CompletionService

from backend.app.api.dependencies import get_completion_service

from backend.app.api.schemas import (
    CompletionRequest,
    CompletionResponse
)

logger = logging.getLogger(__name__)


@asynccontextmanager
async def lifespan(app: FastAPI):

    print("Initializing CodePilot services...")

    # Initialize shared services
    embedding_service = EmbeddingService()
    vector_repository = VectorRepository()
    snapshot_repository = SnapshotRepository()

    # Initialize semantic search
    search_engine = PersistentSearchEngine(
        embedding_service,
        vector_repository
    )

    # Initialize incremental indexing
    indexer = IncrementalIndexer(
        embedding_service,
        vector_repository,
        snapshot_repository
    )

    # Initialize RAG engine
    rag_engine = RAGEngine(
        search_engine,
        ContextBuilder(),
        LLMService()
    )

    # Store reusable services
    app.state.search_engine = search_engine
    app.state.indexer = indexer
    app.state.rag_engine = rag_engine

    # Configure the repository root
    app.state.repo_path = str(
        Path(__file__).resolve().parents[2]
    )
    app.state.completion_service = CompletionService()

    print("CodePilot services initialized.")

    try:
        yield

    finally:

        # Remove application service references
        del app.state.search_engine
        del app.state.indexer
        del app.state.rag_engine
        del app.state.repo_path
        del app.state.completion_service

        print("CodePilot services stopped.")


app = FastAPI(
    title="CodePilot API",
    description="Local-first AI coding assistant",
    version="0.1.0",
    lifespan=lifespan
)


@app.get("/health", response_model=HealthResponse)
def health():
    return {"status": "healthy"}

@app.post("/index", response_model=IndexResponse)
def index_repository(
    indexer: IncrementalIndexer = Depends(get_indexer),
    repo_path: str = Depends(get_repo_path)
):

    try:
        # Synchronize repository changes
        result = indexer.index(repo_path)

        return IndexResponse(**asdict(result))

    except OperationalError:
        logger.exception("Database unavailable")

        raise HTTPException(
            status_code=503,
            detail="Database unavailable"
        )

    except RuntimeError as exc:

        if str(exc) == "Repository changed during indexing. Retry.":
            raise HTTPException(
                status_code=409,
                detail="Repository changed during indexing. Retry."
            )

        logger.exception("Indexing failed")

        raise HTTPException(
            status_code=500,
            detail="Indexing failed"
        )

    except Exception:
        logger.exception("Unexpected indexing error")

        raise HTTPException(
            status_code=500,
            detail="Indexing failed"
        )

@app.post("/search", response_model=SearchResponse)
def search(
    body: QueryRequest,
    engine: PersistentSearchEngine = Depends(get_search_engine)
):

    try:
        # Retrieve relevant code chunks
        results = engine.search(
            body.query,
            body.top_k
        )

        # Convert internal results into API responses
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

    except OperationalError:
        logger.exception("Database unavailable")

        raise HTTPException(
            status_code=503,
            detail="Database unavailable"
        )

    except Exception:
        logger.exception("Semantic search failed")

        raise HTTPException(
            status_code=500,
            detail="Semantic search failed"
        )

@app.post("/chat", response_model=ChatResponse)
def chat(
    body: QueryRequest,
    engine: RAGEngine = Depends(get_rag_engine)
):

    try:
        # Execute the existing RAG pipeline
        response = engine.ask(
            body.query,
            body.top_k
        )

        return ChatResponse(

            answer=response.answer,

            # Convert source references
            sources=[
                SourceResponse(**asdict(source))
                for source in response.sources
            ],

            # Convert citation validation results
            citations=CitationResponse(
                **asdict(response.citations)
            ),

            # Expose performance metrics
            metrics=MetricsResponse(
                retrieved_chunks=response.retrieved_chunks,
                relevant_chunks=response.relevant_chunks,
                estimated_context_tokens=response.estimated_context_tokens,
                retrieval_latency=response.retrieval_latency,
                augmentation_latency=response.augmentation_latency,
                generation_latency=response.generation_latency,
                validation_latency=response.validation_latency,
                total_latency=response.total_latency
            )
        )

    except OperationalError:
        logger.exception("Database unavailable")

        raise HTTPException(
            status_code=503,
            detail="Database unavailable"
        )

    except RuntimeError:
        logger.exception("RAG execution failed")

        raise HTTPException(
            status_code=503,
            detail="AI service unavailable"
        )

    except Exception:
        logger.exception("Unexpected chat error")

        raise HTTPException(
            status_code=500,
            detail="Chat request failed"
        )

@app.post(
    "/complete",
    response_model=CompletionResponse
)
def complete_code(
    body: CompletionRequest,
    service: CompletionService = Depends(
        get_completion_service
    )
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

        # Reject overlapping completion requests
        if str(exc) == "Completion service is busy.":
            raise HTTPException(
                status_code=429,
                detail="Completion service is busy."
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