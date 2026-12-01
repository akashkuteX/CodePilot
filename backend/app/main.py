@asynccontextmanager
async def lifespan(app: FastAPI):

    print("Initializing CodePilot services...")

    # Initialize embedding service
    embedding_service = EmbeddingService()

    # Initialize database repositories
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

    # Initialize RAG pipeline
    rag_engine = RAGEngine(
        search_engine,
        ContextBuilder(),
        LLMService()
    )

    # Initialize FIM completion service
    completion_service = CompletionService()

    # Store shared application dependencies
    app.state.search_engine = search_engine
    app.state.indexer = indexer
    app.state.rag_engine = rag_engine
    app.state.completion_service = completion_service

    # Resolve repository root
    app.state.repo_path = str(
        Path(__file__).resolve().parents[2]
    )

    print("CodePilot services initialized.")

    try:
        yield

    finally:
        # Close persistent HTTP connections
        completion_service.close()

        # Remove application dependencies
        del app.state.completion_service
        del app.state.search_engine
        del app.state.indexer
        del app.state.rag_engine
        del app.state.repo_path

        print("CodePilot services stopped.")