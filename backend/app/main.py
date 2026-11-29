from contextlib import asynccontextmanager
from pathlib import Path
from fastapi import FastAPI

from .embeddings.service import EmbeddingService
from .storage.vector_repository import VectorRepository
from .storage.snapshot_repository import SnapshotRepository
from .retrieval.persistent_search import PersistentSearchEngine
from .indexing.incremental_indexer import IncrementalIndexer
from .rag.context_builder import ContextBuilder
from .rag.engine import RAGEngine
from .llm.service import LLMService
from .api.schemas import HealthResponse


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

    print("CodePilot services initialized.")

    try:
        yield

    finally:

        # Remove application service references
        del app.state.search_engine
        del app.state.indexer
        del app.state.rag_engine
        del app.state.repo_path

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