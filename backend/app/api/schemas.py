from pydantic import BaseModel, Field, ConfigDict
from typing import Any
from datetime import datetime


# Shared request contract for search and chat
class QueryRequest(BaseModel):

    model_config = ConfigDict(
        str_strip_whitespace=True,
        extra="forbid"
    )

    query: str = Field(min_length=1, max_length=4000)
    top_k: int = Field(default=5, ge=1, le=20)


# Application health response
class HealthResponse(BaseModel):

    status: str


# Individual semantic search result
class SearchResultResponse(BaseModel):

    file_path: str
    symbol_name: str
    start_line: int
    end_line: int
    code: str
    score: float


# Collection of search results
class SearchResponse(BaseModel):

    results: list[SearchResultResponse]


# Incremental indexing statistics
class IndexResponse(BaseModel):

    added_files: int
    modified_files: int
    deleted_files: int
    unchanged_files: int

    generated_embeddings: int
    reused_embeddings: int
    deleted_chunks: int
    updated_metadata: int

    total_latency: float


# Source reference returned by RAG
class SourceResponse(BaseModel):

    source_id: int
    file_path: str
    symbol_name: str
    start_line: int
    end_line: int


# Citation validation results
class CitationResponse(BaseModel):

    valid_citations: list[int]
    invalid_citations: list[int]
    has_citations: bool


# RAG performance statistics
class MetricsResponse(BaseModel):

    retrieved_chunks: int
    relevant_chunks: int
    estimated_context_tokens: int

    retrieval_latency: float
    augmentation_latency: float
    generation_latency: float
    validation_latency: float
    total_latency: float


# Complete chat response
class ChatResponse(BaseModel):

    answer: str
    sources: list[SourceResponse]
    citations: CitationResponse
    metrics: MetricsResponse

class CompletionRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    prefix: str = Field(max_length=3000)
    suffix: str = Field(default="", max_length=1000)


class CompletionResponse(BaseModel):
    completion: str
    total_latency: float
    generation_latency: float
    generated_tokens: int

class AgentRequest(BaseModel):
    model_config = ConfigDict(
        str_strip_whitespace=True,
        extra="forbid"
    )

    query: str = Field(
        min_length=1,
        max_length=2000
    )


class ToolExecutionResponse(BaseModel):
    name: str
    arguments: dict[str, Any]
    success: bool
    latency: float


class AgentAPIResponse(BaseModel):
    answer: str
    iterations: int
    tool_calls: list[ToolExecutionResponse]
    total_latency: float
    completed: bool

class JobSubmissionResponse(BaseModel):

    job_id: str
    status: str


class JobStatusResponse(BaseModel):

    job_id: str
    status: str

    created_at: datetime | None = None
    started_at: datetime | None = None
    ended_at: datetime | None = None

    retries_left: int = 0

    result: IndexResponse | None = None
    error: str | None = None