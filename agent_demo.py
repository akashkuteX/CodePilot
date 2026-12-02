from backend.app.agent.engine import AgentEngine
from backend.app.agent.service import AgentLLMService
from backend.app.agent.tools import RepositoryTools

from backend.app.embeddings.service import EmbeddingService
from backend.app.storage.vector_repository import VectorRepository
from backend.app.retrieval.persistent_search import PersistentSearchEngine


embedding_service = EmbeddingService()
repository = VectorRepository()

search_engine = PersistentSearchEngine(
    embedding_service,
    repository
)

repository_tools = RepositoryTools(
    ".",
    search_engine
)

registry = repository_tools.build_registry()
llm_service = AgentLLMService()

agent = AgentEngine(
    registry,
    llm_service
)

try:
    result = agent.run(
        "Read backend/app/completion/prompts.py "
        "and explain how the FIM prompt is constructed."
    )

    print("\nAnswer:")
    print(result.answer)

    print("\nTool executions:")

    for execution in result.tool_calls:
        print(execution)

    print("\nIterations:", result.iterations)
    print("Completed:", result.completed)
    print("Total latency:", round(result.total_latency, 2))

finally:
    llm_service.close()