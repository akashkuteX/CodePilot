from dataclasses import asdict
from functools import lru_cache
from pathlib import Path

from backend.app.embeddings.service import EmbeddingService
from backend.app.storage.vector_repository import VectorRepository
from backend.app.storage.snapshot_repository import SnapshotRepository
from backend.app.indexing.incremental_indexer import IncrementalIndexer


@lru_cache(maxsize=1)
def get_indexer() -> IncrementalIndexer:

    # Initialize dependencies once per worker process
    embedding_service = EmbeddingService()
    vector_repository = VectorRepository()
    snapshot_repository = SnapshotRepository()

    return IncrementalIndexer(
        embedding_service=embedding_service,
        vector_repository=vector_repository,
        snapshot_repository=snapshot_repository,
    )


def index_repository_job(repo_path: str) -> dict:

    # Resolve the repository path
    root = Path(repo_path).resolve()

    if not root.is_dir():
        raise ValueError("Repository directory does not exist.")

    # Execute incremental indexing
    indexer = get_indexer()
    result = indexer.index(str(root))

    # Return serializable indexing metrics
    return asdict(result)