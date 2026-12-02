from fastapi import Request

from ..retrieval.persistent_search import PersistentSearchEngine
from ..indexing.incremental_indexer import IncrementalIndexer
from ..rag.engine import RAGEngine
from backend.app.completion.service import CompletionService
from backend.app.agent.engine import AgentEngine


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

def get_completion_service(
    request: Request
) -> CompletionService:

    return request.app.state.completion_service

# Retrieve the shared agent engine
def get_agent_engine(request: Request) -> AgentEngine:
    return request.app.state.agent_engine