from fastapi import Request

from ..retrieval.persistent_search import PersistentSearchEngine
from ..indexing.incremental_indexer import IncrementalIndexer
from ..rag.engine import RAGEngine


# Retrieve the initialized search engine
def get_search_engine(request: Request) -> PersistentSearchEngine:
    return request.app.state.search_engine


# Retrieve the initialized indexer
def get_indexer(request: Request) -> IncrementalIndexer:
    return request.app.state.indexer


# Retrieve the initialized RAG engine
def get_rag_engine(request: Request) -> RAGEngine:
    return request.app.state.rag_engine


# Retrieve the configured repository path
def get_repo_path(request: Request) -> str:
    return request.app.state.repo_path