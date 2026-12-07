
# CodePilot — AI-Native Coding Assistant

CodePilot is a local-first, repository-aware AI coding assistant that combines semantic code search, Retrieval-Augmented Generation (RAG), incremental indexing, local LLM inference, fill-in-the-middle (FIM) completion, agentic tool calling, human-approved code editing, multi-level Redis caching, and asynchronous background processing.

It provides context-aware assistance directly from a developer's codebase through a CLI, REST API, and VS Code extension.

Built using open-source tools and local infrastructure, without paid LLM APIs.

## Project Highlights

| Metric | Observed Result |
|---|---:|
| Automated backend tests passing | 187 |
| Warm code completion latency | 223.2 ms |
| Code completion latency reduction | 91.4% |
| RAG caching latency reduction | Up to 98.84% |
| Fastest observed RAG cache hit | 66.04 ms |
| Asynchronous indexing submission | 238 ms |
| Automatic indexing retries | 2 |
| Unchanged repository embeddings generated | 0 |

All performance figures represent local development experiments rather than production benchmarks or service-level guarantees.

## Features

### Repository Intelligence

- Python AST-based code parsing.
- Deterministic chunk identifiers and SHA-256 content hashing.
- Semantic code search using Sentence Transformers, pgvector, and HNSW.
- Incremental indexing using Merkle trees.
- Selective embedding regeneration.
- Stale chunk removal and metadata-only updates.
- Atomic synchronization of repository snapshots and vector data.
- PostgreSQL advisory locking for cooperating indexing operations.

### Retrieval-Augmented Generation

- Repository-aware question answering.
- Semantic retrieval using cosine similarity.
- Relevance filtering and context deduplication.
- Context token budgeting.
- Local LLM inference through Ollama and Qwen2.5-Coder.
- Source citations and citation identifier validation.
- Retrieval, augmentation, generation, validation, and total latency metrics.

### REST API and CLI

- Interactive command-line interface.
- FastAPI REST endpoints for indexing, search, chat, completion, and agent execution.
- Pydantic request and response contracts.
- Lifespan-managed services and dependency injection.
- Swagger UI and OpenAPI documentation.
- Structured HTTP error handling.

### VS Code Integration

- Dedicated CodePilot activity bar and sidebar.
- Backend connectivity checks.
- Repository synchronization.
- Semantic code search and RAG chat.
- Typed extension HTTP client.
- Request timeouts and error handling.
- Nonce-based Content Security Policy.
- Text-only rendering of returned content.
- Clickable search results and valid source citations.
- Editor navigation with source line selection.
- Workspace path containment and symbolic-link validation.

### Inline Code Completion

- Python inline code suggestions with ghost text.
- Fill-in-the-middle prompting.
- Tab acceptance.
- Lightweight Qwen2.5-Coder 0.5B Base model.
- Debounced requests.
- Client-side cancellation.
- Stale document version checks.
- Completion concurrency protection.
- Persistent HTTPX connections for low-latency local inference.

### Agentic Tool Calling

- Native Ollama tool calling with Qwen3 1.7B.
- Validated tool registry.
- Strict Pydantic tool argument validation.
- Read-only repository investigation.
- Bounded agent execution loop.
- Tool execution traces and latency measurements.
- Repository file discovery, semantic search, file reading, and reference matching.

### Human-in-the-Loop Code Editing

- Immutable multi-file change proposals.
- Deterministic unified diffs.
- Explicit approval and rejection workflows.
- Thread-safe proposal lifecycle management.
- Original-content hash validation.
- Stale proposal detection.
- Atomic individual file replacement.
- Best-effort rollback.
- Idempotent application of successfully applied proposals.

### Multi-Level Redis Caching

- Query embedding caching.
- Semantic search result caching.
- RAG response caching.
- Deterministic SHA-256 cache keys.
- Merkle-root-based cache versioning.
- Configurable TTL policies.
- Graceful fallback during Redis outages.
- Thread-safe, process-local cache statistics.

### Asynchronous Background Processing

- Persistent Redis task queue using RQ.
- Dedicated background indexing worker.
- Separate Redis instances for caching and job processing.
- Append-only file persistence for queued jobs.
- Asynchronous indexing submission with HTTP 202.
- Job lifecycle tracking and status polling.
- Lazy embedding model initialization.
- Worker-local dependency reuse.
- Bounded automatic retries.
- Failed job registry.
- Sanitized job error responses.
- Configurable execution timeout and result retention.
- Safe repeat execution through incremental indexing.
- Recovery after temporary database outages without restarting the worker.

## Architecture

```mermaid
flowchart TD
    UI[VS Code Webview] <-->|Messages| HOST[TypeScript Extension Host]
    HOST <-->|Local HTTP| API[FastAPI REST API]
    HOST --> NAV[Validated Source Navigator]
    NAV --> EDITOR[VS Code Editor]

    CLI[CLI] --> REPO[Source Repository]

    API --> SYNC[Synchronous Indexing]
    API --> QUEUE[(Persistent Redis Task Queue)]
    QUEUE --> WORKER[RQ Background Worker]

    SYNC --> INDEX[Incremental Indexer]
    WORKER --> INDEX
    CLI --> INDEX
    REPO --> INDEX

    INDEX --> MERKLE[Merkle Snapshot and Change Detection]
    MERKLE --> CHUNK[AST Chunking and Content Hash Comparison]
    CHUNK --> EMBED[Selective Embedding Generation]
    EMBED --> DB[(PostgreSQL + pgvector)]
    CHUNK -->|Metadata and stale chunks| DB

    API --> QUERY[Query Processing]
    CLI --> QUERY

    QUERY --> CACHE[(Redis Cache)]
    QUERY --> QE[Query Embedding]
    QE --> SEARCH[Semantic Retrieval]
    DB --> SEARCH

    SEARCH --> RESULTS[Search Results]
    SEARCH --> CONTEXT[Context and Prompt Builder]
    CONTEXT --> LLM[Ollama - Qwen2.5-Coder]
    LLM --> CITATION[Citation Validator]
    CITATION --> ANSWER[Answer + Sources + Metrics]

    API --> COMPLETION[FIM Completion Service]
    COMPLETION --> SMALL[Qwen2.5-Coder 0.5B Base]

    API --> AGENT[Agent Engine]
    AGENT --> TOOLS[Read-only Repository Tools]
    AGENT --> AGENTLLM[Qwen3 1.7B]
```

Incremental indexing compares repository fingerprints, processes affected files, and regenerates embeddings only for new or modified chunks.

Vector changes and repository snapshots are committed in a shared PostgreSQL transaction. Unchanged repositories skip chunk processing and embedding generation.

The VS Code webview sends messages to the extension host, which communicates with the local FastAPI backend.

Search returns retrieved chunks without LLM generation. Chat builds repository context and generates an answer. Source navigation runs locally in the extension host without requiring a backend request.

Asynchronous indexing separates job submission from execution. The API enqueues indexing work in Redis, and a dedicated RQ worker processes it independently.

## Incremental Indexing

```mermaid
flowchart TD
    A[Scan Repository] --> B[Calculate File Hashes]
    B --> C[Construct Merkle Tree]
    C --> D{Root Changed?}

    D -->|No| E[Return Unchanged Result]
    D -->|Yes| F[Identify Added Modified Deleted Files]

    F --> G[Parse Affected Python Files]
    G --> H[Compare Chunk IDs and Content Hashes]

    H --> I{Chunk Changed?}
    I -->|No| J[Reuse Existing Embedding]
    I -->|Yes| K[Generate New Embedding]

    J --> L[Update Metadata if Needed]
    K --> M[UPSERT Vector Data]

    F --> N[Delete Stale Chunks]

    L --> O[Commit Database Transaction]
    M --> O
    N --> O

    O --> P[Persist Updated Repository Snapshot]
```

The indexer uses deterministic file ordering, SHA-256 file hashes, stable chunk identifiers, and Merkle roots to identify repository changes.

### Indexing behavior

| Change | Action |
|---|---|
| New file | Parse and generate embeddings |
| Modified function | Regenerate affected embeddings |
| Unchanged function | Reuse existing embedding |
| Shifted source lines | Update metadata only |
| Deleted file | Remove associated chunks |
| Unchanged repository | Skip chunk processing and embedding generation |

The repository snapshot and vector changes are saved within the same database transaction.

A PostgreSQL advisory transaction lock serializes cooperating indexing operations.

Stable chunk IDs and UPSERT operations prevent duplicate chunk records during repeated indexing.

The current implementation still scans and hashes repository files to detect changes. Recursive Merkle subtree optimization and filesystem watchers are not implemented.

## Inline Completion Architecture

```mermaid
flowchart LR
    A[Python Editor] --> B[350 ms Debounce]
    B --> C[Prefix and Suffix]
    C --> D[POST /complete]
    D --> E[Concurrency Guard and FIM Prompt]
    E --> F[Persistent HTTPX Client]
    F --> G[Ollama Qwen2.5-Coder 0.5B Base]
    G --> H[Cancellation and Document Version Checks]
    H --> I[Ghost Text]
```

The extension sends up to 3,000 prefix characters and 1,000 suffix characters.

The backend constructs a raw fill-in-the-middle prompt using the model's prefix, suffix, and middle tokens.

### Completion configuration

| Parameter | Value |
|---|---|
| Model | qwen2.5-coder:0.5b-base |
| Context window | 2,048 tokens |
| Generation budget | 32 tokens |
| Temperature | 0.1 |
| Model keep-alive | 10 minutes |
| Extension debounce | 350 ms |
| Maximum prefix | 3,000 characters |
| Maximum suffix | 1,000 characters |

A shared HTTPX client reuses connections and disables environment proxy configuration for local Ollama requests.

FastAPI closes the client during application shutdown.

A nonblocking lock rejects overlapping completion requests with HTTP 429.

Cancelled or stale suggestions are discarded by the extension.

## Agent Execution Architecture

```mermaid
flowchart TD
    U[POST /agent] --> A[Agent Engine]
    A --> M[Qwen3 1.7B via Ollama]
    M --> D{Tool Calls?}

    D -->|Yes| R[Validate Registered Tool Arguments]
    R --> T[Execute Read-only Repository Tool]
    T --> H[Append Bounded Tool Result]
    H --> A

    D -->|No| F[Return Answer and Execution Trace]
    A -->|Limit Reached| I[Return Incomplete Status]
```

The agent can investigate repository contents by selecting and executing registered read-only tools.

### Available tools

| Tool | Arguments | Purpose |
|---|---|---|
| `search_code` | query, top_k | Semantic code retrieval |
| `read_file` | file_path | Read allowed Python source |
| `list_files` | None | Discover repository Python files |
| `find_references` | symbol | Textual symbol matching |

### Execution limits

| Parameter | Limit |
|---|---:|
| Maximum model iterations | 5 |
| Maximum tool calls | 8 |
| Maximum tool result size | Approximately 2,500 characters |
| Maximum serialized history | 7,000 characters |
| Semantic search top_k | 1–5 |

Tool arguments are validated using strict Pydantic schemas.

Repository file reads enforce path containment and allowed-file checks.

Tool results are treated as untrusted data in the agent prompt.

The agent does not expose shell execution or automatic file modification tools.

Tool execution success does not guarantee factual correctness of the final model response.

## Human-in-the-Loop Editing Architecture

```mermaid
flowchart TD
    A[Requested File Replacements] --> B[ProposalService]
    B --> C[Validate Paths Syntax and Hashes]
    C --> D[Generate Unified Diffs]
    D --> E[ProposalStore: Pending]

    E --> F{Human Approval}

    F -->|Reject| G[Rejected]
    F -->|Approve| H[Approved]

    H --> I[Executor: Applying]
    I --> J[Validate Hashes and Back Up Bytes]
    J --> K[Atomic Individual File Replacement]

    K -->|Success| L[Applied]
    J -->|Failure| M[Failed]
    K -->|Failure| N[Best-effort Rollback]
    N --> M
```
## Security and Reliability

CodePilot implements multiple layers of security and operational protection for local AI-assisted software development.

### Security

- API key authentication using constant-time comparison.
- VS Code SecretStorage for secure API key storage.
- Sensitive file and directory exclusion.
- Secret redaction before embedding generation and vector storage.
- Policy-aware incremental indexing.
- Prompt injection mitigation through instruction and context separation.
- Repository path containment and read-only agent tools.
- Atomic Redis-backed fixed-window rate limiting.
- Fail-closed authentication and rate-limit enforcement.

### API Rate Limits

| Endpoint | Requests per minute |
|---|---:|
| `/chat` | 10 |
| `/agent` | 5 |
| `/complete` | 60 |
| `/search` | 30 |
| `/index` | 2 |
| `/index/async` | 5 |
| `/jobs/{job_id}` | 120 |

Rate-limited requests return HTTP 429 with a Retry-After header. Rate limiter unavailability returns HTTP 503.

### Health and Readiness

| Endpoint | Purpose |
|---|---|
| `GET /health` | Application liveness |
| `GET /ready` | Dependency readiness |

Readiness checks run concurrently across PostgreSQL, cache Redis, queue Redis and Ollama.

The readiness endpoint returns HTTP 200 when all dependency checks pass and HTTP 503 when any dependency is unavailable.

### Known Limitations

- Secret redaction is pattern-based and cannot detect every credential.
- Prompt injection mitigation does not guarantee complete protection.
- Rate limits use a shared authenticated identity.
- Redis eviction can affect rate-limit counters.
- Readiness checks verify connectivity, not inference quality or worker availability.
- Public health endpoints are intended for trusted local infrastructure.
- The application is designed for local development rather than unrestricted public deployment.

The editing pipeline is separate from the read-only agent.

The backend generates proposal IDs, content hashes, and unified diffs. The model does not authorize writes.

Frozen dataclasses and tuples protect proposal snapshots against ordinary mutation.

A thread-safe proposal store controls lifecycle transitions, while an executor lock serializes writes through one executor instance.

### Proposal lifecycle

```text
PENDING --> APPROVED --> APPLYING --> APPLIED
   |                        |
   v                        v
REJECTED                  FAILED
```

### Editing components

| Component | Responsibility |
|---|---|
| `models.py` | Immutable proposal snapshots and validated requested changes |
| `proposal_service.py` | Path validation, original-byte hashing, and AST parsing |
| `diff_service.py` | Deterministic unified diffs |
| `proposal_store.py` | In-memory storage and locked lifecycle transitions |
| `executor.py` | Approval enforcement, stale checks, file replacement, and rollback |

### Editing constraints

- Maximum of three existing Python files per proposal.
- Maximum of 6,000 characters per replacement.
- Executor intended for UTF-8 source files.
- New file creation is not supported.
- File deletion is not supported.
- Shell execution is not supported.
- Explicit approval is required before applying changes.

Before writing, the executor validates all original file hashes and retains original bytes for rollback.

Each target is rechecked before replacement.

The executor writes a temporary file in the same directory, flushes and synchronizes its contents, and uses `os.replace()` for atomic individual file replacement.

Successfully applied proposals return their existing result on repeated apply requests.

On a handled failure, previously modified files are restored in reverse order where possible. Rollback failures are reported.

This is not a multi-file database-style transaction or a durable recovery system.

Proposals and backups are stored in memory. Locks are process-local, and external edits can race with validation and replacement.

AST parsing does not establish semantic correctness or security.

LLM-generated replacements, editing API endpoints, VS Code approval controls, and automatic re-indexing are not connected yet.

## Multi-Level Caching Architecture

```mermaid
flowchart TD
    Q[API Chat Request] --> V[Read Repository Merkle Root]
    V --> R{RAG Cache Hit?}

    R -->|Yes| A[Return Cached Response]
    R -->|No| S{Search Cache Hit?}

    S -->|Yes| C[Build Context]
    S -->|No| E{Embedding Cache Hit?}

    E -->|No| M[Generate Query Embedding]
    E -->|Yes| P[Vector Search]
    M --> P

    P --> C
    C --> L[Local LLM Generation]
    L --> T[Validate Citations]
    T --> W[Cache Eligible Response if Version Unchanged]
    W --> A
```

CodePilot uses three cache layers to reduce redundant embedding generation, vector retrieval, and LLM inference.

### Cache policies

| Cache Layer | Cached Data | TTL |
|---|---|---|
| Embedding | Query embeddings | 24 hours |
| Search | Semantic retrieval results | 10 minutes |
| RAG | Eligible generated responses | 5 minutes |

### Cache key design

Cache keys use deterministic SHA-256 hashes of relevant inputs and configuration.

```text
codepilot:v1:<namespace>:<sha256_digest>
```

Search and RAG cache keys include the repository path and indexed Merkle root.

Other relevant key components include model identity, embedding dimensions, query, retrieval configuration, and prompt configuration.

Query embeddings are independent of repository versions.

### Cache invalidation

When repository content changes and indexing completes, the stored Merkle root changes.

The new root produces different search and RAG cache keys, making previous-version entries unreachable through the current version.

Old entries expire through TTL or are evicted by Redis.

This avoids scanning Redis to explicitly delete every repository-dependent cache entry.

### RAG cache eligibility

RAG responses are cached only when:

- Retrieved context is nonempty.
- At least one valid citation exists.
- No invalid citations exist.
- The repository version remains unchanged during processing.

Citation identifier validity does not establish factual accuracy.

### Cache failure handling

Redis is optional for API caching.

When Redis becomes unavailable, requests fall back to normal computation rather than failing solely because of the cache.

### Cache Redis configuration

| Parameter | Value |
|---|---|
| Redis version | 7.4 |
| Host | 127.0.0.1 |
| Host port | 6379 |
| Memory limit | 128 MB |
| Eviction policy | allkeys-lru |
| Persistence | Disabled |
| Connection timeout | 1 second |
| Operation timeout | 1 second |

Cache statistics are thread-safe but process-local.

The CLI is not currently wired to the shared API cache.

## Asynchronous Background Indexing

CodePilot supports asynchronous repository indexing using Redis and RQ.

Clients can submit indexing requests without waiting for repository scanning, embedding generation, or database operations to complete.

### Background processing architecture

```mermaid
sequenceDiagram
    participant C as API Client
    participant A as FastAPI
    participant R as Redis Task Queue
    participant W as RQ Worker
    participant P as PostgreSQL

    C->>A: POST /index/async
    A->>R: Enqueue indexing job
    R-->>A: Job ID
    A-->>C: HTTP 202 Accepted

    W->>R: Fetch queued job
    W->>W: Initialize or reuse dependencies
    W->>P: Execute incremental indexing

    C->>A: GET /jobs/{job_id}
    A->>R: Retrieve job status
    R-->>A: Running
    A-->>C: HTTP 200

    P-->>W: Commit indexing result
    W->>R: Store completed result

    C->>A: GET /jobs/{job_id}
    A->>R: Retrieve job result
    R-->>A: Completed + result
    A-->>C: HTTP 200
```

### Job processing components

| Component | Responsibility |
|---|---|
| `connection.py` | Redis queue connection configuration |
| `queue_service.py` | Job submission, retrieval, retries, and status mapping |
| `tasks.py` | Background indexing task and lazy dependency initialization |
| `worker.py` | Dedicated RQ worker execution |
| `api/schemas.py` | Job submission and status response contracts |
| `main.py` | Asynchronous indexing and job status endpoints |

### Separate Redis instances

Caching and background processing use separate Redis instances because they have different durability and eviction requirements.

| Property | Cache Redis | Queue Redis |
|---|---|---|
| Container | codepilot-redis | codepilot-redis-queue |
| Host port | 6379 | 6380 |
| Memory limit | 128 MB | 128 MB |
| Eviction policy | allkeys-lru | noeviction |
| Persistence | Disabled | AOF |
| Persistent volume | No | Yes |
| Purpose | Disposable cached results | Job processing and tracking |

Cache entries can be evicted because they can be recomputed.

Queued jobs must not be silently evicted to make room for new cache entries.

The queue Redis instance uses `noeviction` to reject memory-growing writes when its memory limit is reached rather than evict existing job data.

AOF persistence uses `appendfsync everysec`, which improves durability but does not guarantee zero data loss during abrupt failures.

### Job lifecycle

```mermaid
stateDiagram-v2
    [*] --> Queued
    Queued --> Running
    Running --> Completed: Success
    Running --> Queued: Failure with retries remaining
    Running --> Failed: Retries exhausted
    Completed --> [*]
    Failed --> [*]
```

The API maps RQ's internal `started` status to `running` and `finished` status to `completed`.

### Job configuration

| Parameter | Default |
|---|---|
| Queue name | indexing |
| Execution timeout | 600 seconds |
| Successful result retention | 3,600 seconds |
| Failed job retention | 86,400 seconds |
| Maximum automatic retries | 2 |
| Maximum execution attempts | 3 |
| Retry strategy | Immediate retries |

Maximum execution attempts are calculated as:

```text
Maximum attempts = 1 initial attempt + maximum retries
```

### Worker dependency reuse

The worker lazily initializes its indexing dependencies on the first indexing job.

The embedding service, vector repository, snapshot repository, and incremental indexer are reused through a worker-local cached initializer.

This avoids loading the embedding model for every job processed by the same worker.

The initialized dependencies are not shared between processes and are lost when the worker restarts.

The API process and background worker may each maintain their own embedding model instance.

### Windows worker compatibility

The local development worker uses RQ's `SimpleWorker` with `TimerDeathPenalty` for Windows compatibility.

This allows background job execution without relying on Unix-specific process operations.

The development worker provides weaker execution isolation than a conventional production worker.

Timeout enforcement may be limited during some blocking native operations, and long-running jobs do not receive the same heartbeat behavior as standard isolated workers.

### Retry and failure handling

When an indexing job fails, RQ automatically retries it while retry attempts remain.

All retries retain the original job ID.

After retries are exhausted, the job is moved to the failed job registry.

The API exposes a sanitized failure message rather than returning internal exception details or stack traces.

```json
{
  "status": "failed",
  "retries_left": 0,
  "result": null,
  "error": "Indexing job failed."
}
```

The current implementation retries all job exceptions rather than distinguishing transient failures from permanent failures.

Retries execute immediately. Exponential backoff and jitter are not implemented.

### Idempotent indexing

Background jobs can be executed more than once because of retries, failures, or explicit resubmission.

CodePilot protects the intended indexed database state using:

- Merkle-root-based change detection.
- Stable chunk identifiers.
- Content hash comparison.
- PostgreSQL UPSERT operations.
- Shared database transactions.
- PostgreSQL advisory transaction locking.

When the repository remains unchanged, repeated indexing skips embedding generation and avoids redundant chunk modifications.

This provides safe repeat execution for the intended indexed state.

It does not guarantee exactly-once execution, identical job response metrics, or duplicate job submission prevention.

### Database failure recovery

A manual failure experiment intentionally stopped PostgreSQL while an indexing job was submitted.

The worker detected the connection failure, performed two automatic retries, and moved the job into the failed job registry after the third failed attempt.

PostgreSQL was subsequently restarted.

A newly submitted indexing job completed successfully using the same worker process.

The original failed job remained failed.

Restoring PostgreSQL does not automatically restart jobs that have already exhausted their retries.

## Evaluation & Benchmarks

CodePilot includes an evaluation framework for measuring retrieval quality, generation accuracy, citation validity, abstention behavior, and concurrent API performance.

| Metric | Baseline |
|---|---:|
| Retrieval Recall@5 | 62.96% |
| Retrieval MRR@5 | 0.4056 |
| Expected fact coverage | 70.97% |
| Citation identifier validity | 100% |
| Citation presence | 33.33% |
| Average RAG latency | 8.147s |
| Concurrent throughput improvement | 2.25x |
| Concurrent benchmark success rate | 100% |
| Evaluation dataset | 30 questions |

All benchmarks were performed using local infrastructure and open-source models.

For detailed results, methodology, limitations, and reproduction instructions, see the [Evaluation Report](docs/evaluation.md).

## Technology Stack

| Component | Technology |
|---|---|
| Backend language | Python |
| Source parsing | Python AST |
| Embeddings | all-MiniLM-L6-v2 |
| Embedding dimensions | 384 |
| Database | PostgreSQL 16 |
| Vector storage | pgvector |
| Vector search | HNSW, cosine similarity |
| Change detection | Merkle trees, SHA-256 |
| RAG inference | Ollama, Qwen2.5-Coder 3B |
| Inline completion | Ollama, Qwen2.5-Coder 0.5B Base |
| Agent inference | Ollama, Qwen3 1.7B |
| REST API | FastAPI, Uvicorn |
| Data validation | Pydantic |
| API documentation | OpenAPI, Swagger UI |
| Backend HTTP client | HTTPX |
| VS Code extension | TypeScript, VS Code Extension API |
| Webview | HTML, CSS, JavaScript |
| Extension HTTP client | Node.js fetch, AbortController |
| Safe editing | dataclasses, difflib, hashlib, threading, tempfile, os.replace |
| Cache | Redis 7.4, redis-py |
| Task queue | Redis, RQ |
| Background execution | RQ Worker |
| Queue persistence | Redis AOF |
| Infrastructure | Docker Compose |
| Testing | Pytest, unittest.mock, FastAPI TestClient |
| Version control | Git, GitHub |

## Project Structure

```text
CodePilot/
├── backend/
│   ├── app/
│   │   ├── api/             # API schemas and dependency injection
│   │   ├── indexing/        # AST parsing and incremental indexing
│   │   ├── embeddings/      # Embedding generation and similarity
│   │   ├── retrieval/       # Semantic search
│   │   ├── storage/         # Vector storage, snapshots and SQL schema
│   │   ├── llm/             # Local LLM inference
│   │   ├── rag/             # Context, prompts, orchestration and citations
│   │   ├── completion/      # FIM prompts and completion service
│   │   ├── agent/           # Registry, tools, prompts and agent engine
│   │   ├── editing/         # Proposals, diffs, approval and executor
│   │   ├── caching/         # Cache service, keys and version provider
│   │   ├── jobs/
│   │   │   ├── __init__.py
│   │   │   ├── connection.py
│   │   │   ├── queue_service.py
│   │   │   ├── tasks.py
│   │   │   └── worker.py
│   │   └── main.py
│   ├── tests/
│   │   ├── test_queue_service.py
│   │   ├── test_jobs_api.py
│   │   ├── test_cache_service.py
│   │   └── ...
│   └── requirements.txt
├── extension/
│   ├── src/
│   │   ├── extension.ts
│   │   ├── apiClient.ts
│   │   ├── chatViewProvider.ts
│   │   ├── sourceNavigator.ts
│   │   ├── inlineCompletionProvider.ts
│   │   ├── debounce.ts
│   │   └── types.ts
│   ├── media/
│   │   ├── icon.svg
│   │   ├── main.js
│   │   └── styles.css
│   ├── package.json
│   └── tsconfig.json
├── cli.py
├── docker-compose.yml
├── .env.example
└── README.md
```

## Getting Started

### Prerequisites

- Python 3.10+
- Git
- Docker Desktop
- Ollama
- Node.js 22 recommended for extension development
- npm
- VS Code 1.90 or later
- GPU optional but recommended

The project has been developed and tested primarily on Windows.

### 1. Clone the repository

```powershell
git clone https://github.com/akashkuteX/CodePilot.git
cd CodePilot
```

### 2. Create a virtual environment

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
```

### 3. Install dependencies

```powershell
pip install -r backend/requirements.txt
pip install pytest
```

### 4. Configure environment variables

```powershell
Copy-Item .env.example .env
```

Set `POSTGRES_PASSWORD` to a local password in `.env`.

The default PostgreSQL configuration uses:

| Parameter | Default |
|---|---|
| Host | 127.0.0.1 |
| Port | 5433 |
| Database | codepilot |
| User | codepilot |

The default Ollama endpoint is:

```text
http://localhost:11434
```

### Cache configuration

```dotenv
REDIS_HOST=127.0.0.1
REDIS_PORT=6379
REDIS_DB=0
CACHE_ENABLED=true
```

Set `CACHE_ENABLED=false` to bypass API caching.

### Background queue configuration

```dotenv
QUEUE_REDIS_HOST=127.0.0.1
QUEUE_REDIS_PORT=6380
QUEUE_REDIS_DB=0
INDEX_QUEUE_NAME=indexing
INDEX_JOB_TIMEOUT=600
INDEX_JOB_RESULT_TTL=3600
INDEX_JOB_MAX_RETRIES=2
```

### Optional model configuration

```dotenv
OLLAMA_COMPLETION_MODEL=qwen2.5-coder:0.5b-base
OLLAMA_AGENT_MODEL=qwen3:1.7b
```

Never commit `.env` or credentials.

### 5. Start infrastructure

```powershell
docker compose up -d
```

Verify the containers:

```powershell
docker compose ps
```

Expected services:

| Container | Host Port |
|---|---:|
| codepilot-postgres | 5433 |
| codepilot-redis | 6379 |
| codepilot-redis-queue | 6380 |

Verify PostgreSQL:

```powershell
docker exec codepilot-postgres pg_isready -U codepilot -d codepilot
```

Verify cache Redis:

```powershell
docker exec codepilot-redis redis-cli ping
```

Verify queue Redis:

```powershell
docker exec codepilot-redis-queue redis-cli ping
```

Both Redis instances should return `PONG`.

### 6. Initialize the database

```powershell
Get-Content backend/app/storage/schema.sql -Raw | docker exec -i codepilot-postgres psql -v ON_ERROR_STOP=1 -U codepilot -d codepilot
```

### 7. Download local models

```powershell
ollama pull qwen2.5-coder:3b
ollama pull qwen2.5-coder:0.5b-base
ollama pull qwen3:1.7b
```

Ensure Ollama is running.

The Sentence Transformer embedding model downloads automatically on first initialization.

### 8. Start the FastAPI backend

From the repository root:

```powershell
python -m uvicorn backend.app.main:app --host 127.0.0.1 --port 8000
```

API documentation:

- Swagger UI: http://127.0.0.1:8000/docs
- OpenAPI: http://127.0.0.1:8000/openapi.json
- Health endpoint: http://127.0.0.1:8000/health

### 9. Start the background worker

Open a separate PowerShell terminal:

```powershell
cd D:\CodePilot
.\.venv\Scripts\Activate.ps1

python -m backend.app.jobs.worker
```

Replace `D:\CodePilot` with your local repository path.

Expected output:

```text
Listening to queue: indexing
Worker started
Listening on indexing...
```

The worker must remain running to process asynchronous indexing jobs.

The synchronous indexing endpoint and CLI do not require the background worker.

## CLI Usage

### Index the repository

```powershell
python cli.py index --path .
```

### Count stored chunks

```powershell
python cli.py count
```

### Search the codebase

```powershell
python cli.py search --query "How are embeddings generated?" --top-k 5
```

### Ask a repository-aware question

```powershell
python cli.py chat --query "How does incremental indexing work?" --metrics
```

### Start interactive chat

```powershell
python cli.py chat
```

Type `exit` or `quit` to end interactive chat.

Repeating the index command synchronizes changes rather than rebuilding every embedding.

**Note:** Use a dedicated database for a single repository. Initial synchronization can remove stale existing chunks. Do not reuse a database containing another project's index.

## REST API Usage

### Available endpoints

| Method | Endpoint | Description |
|---|---|---|
| GET | `/health` | Application liveness |
| POST | `/index` | Synchronous repository indexing |
| POST | `/index/async` | Submit background indexing job |
| GET | `/jobs/{job_id}` | Retrieve job status and result |
| POST | `/search` | Semantic code search |
| POST | `/chat` | Repository-aware RAG chat |
| POST | `/complete` | Inline code completion |
| POST | `/agent` | Bounded read-only agent investigation |

### Health check

```powershell
Invoke-RestMethod -Uri "http://127.0.0.1:8000/health"
```

The health endpoint indicates application liveness, not readiness of every dependency.

### Synchronous indexing

```powershell
Invoke-RestMethod `
    -Method Post `
    -Uri "http://127.0.0.1:8000/index"
```

The request waits until indexing completes.

### Asynchronous indexing

Submit a background indexing job:

```powershell
$job = Invoke-RestMethod `
    -Method Post `
    -Uri "http://127.0.0.1:8000/index/async"

$job | ConvertTo-Json
```

Example response:

```json
{
  "job_id": "4ae1d679-1ae6-454a-a854-b74aeb3fe6af",
  "status": "queued"
}
```

The endpoint returns HTTP 202 Accepted.

The queued response acknowledges submission rather than successful indexing. A fast worker may already have started processing the job by the time the response arrives.

### Retrieve job status

```powershell
Invoke-RestMethod `
    -Uri "http://127.0.0.1:8000/jobs/$($job.job_id)" |
    ConvertTo-Json -Depth 5
```

Example completed response:

```json
{
  "job_id": "4ae1d679-1ae6-454a-a854-b74aeb3fe6af",
  "status": "completed",
  "created_at": "2026-12-05T12:33:50.000988Z",
  "started_at": "2026-12-05T12:33:50.014523Z",
  "ended_at": "2026-12-05T12:33:56.174411Z",
  "retries_left": 2,
  "result": {
    "added_files": 0,
    "modified_files": 0,
    "deleted_files": 0,
    "unchanged_files": 96,
    "generated_embeddings": 0,
    "reused_embeddings": 0,
    "deleted_chunks": 0,
    "updated_metadata": 0,
    "total_latency": 6.156410299998242
  },
  "error": null
}
```

A successful job can retain unused retries.

`started_at` represents the recorded execution start and may reflect the latest attempt rather than the first attempt.

### Poll a background job

```powershell
for ($i = 0; $i -lt 120; $i++) {

    $status = Invoke-RestMethod `
        -Uri "http://127.0.0.1:8000/jobs/$($job.job_id)"

    Write-Host "Status: $($status.status)"

    if ($status.status -in @(
        "completed",
        "failed",
        "stopped",
        "canceled"
    )) {
        $status | ConvertTo-Json -Depth 5
        break
    }

    Start-Sleep -Seconds 1
}
```

This example polls for up to 120 iterations. It does not cancel a job that remains active after polling ends.

### Job API status codes

| HTTP Status | Meaning |
|---|---|
| 202 | Indexing job accepted |
| 200 | Job status retrieved successfully |
| 404 | Job not found or expired |
| 503 | Redis task queue unavailable |

A failed indexing job can still return HTTP 200 when its status is retrieved successfully.

The HTTP status describes the status retrieval request, while the response body describes the background job.

### Semantic search

```powershell
$body = @{
    query = "How are embeddings generated?"
    top_k = 5
} | ConvertTo-Json

Invoke-RestMethod `
    -Uri "http://127.0.0.1:8000/search" `
    -Method Post `
    -ContentType "application/json" `
    -Body $body
```

### RAG chat

```powershell
$body = @{
    query = "How does incremental indexing work?"
    top_k = 5
} | ConvertTo-Json

Invoke-RestMethod `
    -Uri "http://127.0.0.1:8000/chat" `
    -Method Post `
    -ContentType "application/json" `
    -Body $body
```

Search and chat accept:

- Nonblank queries up to 4,000 characters.
- `top_k` values from 1 to 20.
- Default `top_k` of 5.

Run indexing before searching or chatting.

Invalid input returns HTTP 422.

Repository changes during synchronous indexing can return HTTP 409.

Dependency failures can return HTTP 503, and unexpected errors can return HTTP 500.

The API initializes shared services once per process using FastAPI lifespan.

Explicit response schemas separate internal data models from client contracts.

### Code completion API

```powershell
$body = @{
    prefix = "def add(a, b):`n    "
    suffix = ""
} | ConvertTo-Json

Invoke-RestMethod `
    -Uri "http://127.0.0.1:8000/complete" `
    -Method Post `
    -ContentType "application/json" `
    -Body $body |
    Format-List
```

Response fields:

| Field | Description |
|---|---|
| completion | Generated code |
| total_latency | Backend execution time in seconds |
| generation_latency | Generation time in seconds |
| generated_tokens | Number of generated tokens |

Prefix is required and limited to 3,000 characters.

Suffix defaults to an empty string and is limited to 1,000 characters.

Whitespace is preserved.

| HTTP Status | Meaning |
|---|---|
| 200 | Completion generated |
| 422 | Invalid request |
| 429 | Completion service busy |
| 503 | Inference unavailable |
| 500 | Unexpected failure |

Completion does not require repository indexing.

### Read-only agent API

```powershell
$body = @{
    query = "Read backend/app/completion/prompts.py and explain the FIM prompt."
} | ConvertTo-Json

Invoke-RestMethod `
    -Uri "http://127.0.0.1:8000/agent" `
    -Method Post `
    -ContentType "application/json" `
    -Body $body |
    ConvertTo-Json -Depth 20
```

The response includes:

| Field | Description |
|---|---|
| answer | Final agent response |
| iterations | Number of model iterations |
| tool_calls | Tool execution traces |
| total_latency | Execution time in seconds |
| completed | Whether a final nonempty model response was produced |

Each tool trace records the tool name, arguments, execution success, and latency.

A configured execution limit can return HTTP 200 with `completed=false`.

`completed=true` does not establish verified task success.

The agent is currently available through the REST API, not the extension UI.

## VS Code Extension Usage

The extension currently runs in an Extension Development Host and is not published to the VS Code Marketplace.

### 1. Build the extension

Keep the FastAPI backend running in a separate terminal.

From the repository root:

```powershell
cd extension
npm install
npm run compile
```

### 2. Launch the development host

```powershell
$repo = (Resolve-Path ..).Path

code --new-window --extensionDevelopmentPath="$repo\extension" "$repo"
```

If VS Code redirects to the original development window or opens without a folder, use **Workspaces: Add Folder to Workspace** in the testing window.

Add the CodePilot repository and save the workspace outside the repository using **File > Save Workspace As**.

Example:

```powershell
code --new-window --extensionDevelopmentPath="D:\CodePilot\extension" "D:\CodePilot-Test.code-workspace"
```

The saved workspace must contain exactly one local folder pointing to the indexed repository.

The development and testing windows share the same files on disk.

After TypeScript changes, compile again and use **Developer: Reload Window** in the testing host.

### 3. Open CodePilot

Open the CodePilot activity bar icon.

Verify that the status reads:

```text
Backend connected
```

### Extension controls

| Control | Behavior |
|---|---|
| Reconnect | Check backend connectivity |
| Index Repository | Synchronize the configured repository |
| Search | Retrieve relevant code chunks |
| Send | Generate a repository-aware answer |
| Enter | Submit a chat query |
| Shift+Enter | Insert a newline |

The existing extension indexing control uses the synchronous indexing endpoint.

The asynchronous indexing and polling APIs are currently available through REST. Extension integration with background job status is pending.

### Example queries

- How are embeddings generated?
- How does incremental indexing work?
- How does the RAG engine validate citations?
- How are Redis cache keys generated?
- How does the background indexing worker handle failures?

### 4. Source navigation

Click a file path in a search result or a valid citation in a chat response to open the file and select its source lines.

The extension converts one-based AST line numbers into zero-based VS Code positions.

The navigator rejects:

- Absolute paths.
- Paths escaping the workspace.
- Symbolic links resolving outside the workspace.
- Invalid source line ranges.

Outdated source line ranges may require reindexing.

Navigation is independent of backend requests and can be used while another chat request is running.

These checks mitigate ordinary path traversal but are not a complete filesystem sandbox.

The workspace must match the repository indexed by the backend.

### 5. Inline code completion

Open a local Python file in the development host.

Type a function declaration:

```python
def is_even(n):
```

Press Enter and pause.

CodePilot can display a ghost-text suggestion. Press Tab to accept it.

Ensure VS Code inline suggestions are enabled.

Disable competing completion extensions when isolating CodePilot behavior.

## Troubleshooting

### Backend disconnected

Verify the API directly:

```powershell
Invoke-RestMethod `
    -Uri "http://127.0.0.1:8000/health" `
    -TimeoutSec 10
```

Wait for backend initialization to finish.

Click Reconnect or reload the testing window.

### PostgreSQL unavailable

```powershell
docker compose ps

docker start codepilot-postgres

docker exec codepilot-postgres pg_isready -U codepilot -d codepilot
```

### Redis cache unavailable

```powershell
docker start codepilot-redis

docker exec codepilot-redis redis-cli ping
```

API caching falls back to computation when Redis cache operations fail.

### Redis task queue unavailable

```powershell
docker start codepilot-redis-queue

docker exec codepilot-redis-queue redis-cli ping
```

Asynchronous job submission and status retrieval require the queue Redis instance.

### Background jobs remain queued

Verify that the worker is running:

```powershell
python -m backend.app.jobs.worker
```

Confirm that the API and worker use the same Redis queue connection and queue name.

Inspect the worker terminal for execution errors.

### Inspect failed jobs

```powershell
docker exec codepilot-redis-queue redis-cli ZRANGE rq:failed:indexing 0 -1
```

The failed job registry retains failed job identifiers according to the configured retention policy.

### Missing or invalid citations

The extension displays a warning when citations are missing or invalid.

Use semantic Search to inspect retrieved code directly.

Citation identifier validation does not guarantee that the answer is supported by the cited source.

### Inline completion not appearing

Check FastAPI logs for `/complete` requests.

HTTP 429 indicates another completion is running.

HTTP 200 does not guarantee that the editor displays a suggestion.

Check cancellation, document changes, and inline suggestion settings.

Inspect model residency:

```powershell
ollama ps
```

Cold model starts can be slower than warm requests.

## Performance

Preliminary measurements were collected on the local development environment.

### Hardware

| Component | Configuration |
|---|---|
| Operating system | Windows 11 |
| GPU | NVIDIA GTX 1650 Ti |
| GPU memory | 4 GB VRAM |
| System memory | Approximately 16 GB RAM |
| Inference | Local Ollama |

### Initial RAG and indexing measurements

| Metric | Observed Result |
|---|---:|
| Local LLM generation throughput | 58.24 tokens/sec |
| RAG retrieval latency | 1.068 s |
| RAG generation latency | 10.162 s |
| End-to-end CLI RAG latency | 11.231 s |
| Unchanged repository synchronization, 47 files | 3.519 s |
| Embeddings generated during unchanged synchronization | 0 |
| VS Code embeddings query, reported backend latency | 56.07 s |
| VS Code incremental indexing query, reported backend latency | 45.17 s |

Indexing latency excludes embedding model initialization.

Comparative speedup against full indexing has not yet been formally measured.

The CLI and extension observations use different requests or runtime conditions and do not isolate extension overhead.

### Day 7 — Completion latency optimization

| Metric | Before | After |
|---|---:|---:|
| Mean backend latency | 2,583.4 ms | 223.2 ms |
| Latency reduction | — | 91.4% |
| Speedup | — | 11.6x |
| Mean backend minus Ollama duration | Not measured directly | 1.92 ms |
| Estimated latency including debounce | 2,933 ms | 573 ms |

Baseline measurements used five sequential requests, each generating 32 tokens.

After optimization, three logged warm requests measured:

- 177.56 ms
- 222.90 ms
- 269.07 ms

The optimization combined persistent HTTPX client reuse and `trust_env=False`.

Their individual contributions were not isolated.

The completion model was observed running fully on GPU.

Estimated editor latency excludes additional transport and rendering overhead and is not a measured end-to-end percentile.

### Day 8 — Agent experiments

| Metric | Initial Demo | Revised Descriptions and Prompt |
|---|---:|---:|
| Total latency | 57.13 s | 9.70 s |
| Iterations | 3 | 2 |
| Successful tool calls | 1/2 | 1/1 |

The revised run selected `read_file` correctly.

Observed latency was approximately 83% lower, but these are individual runs. Model warm-up and caching may contribute.

A subsequent live API request took 15.47 seconds and successfully read the requested file, yet generated an incorrect FIM example.

Tool execution success does not guarantee answer faithfulness.

Qwen3 1.7B reported approximately 1.7 GB and 100% GPU placement in Ollama.

Simultaneous model residency was not verified.

### Day 10 — Redis caching benchmarks

| Benchmark | Uncached | Cached | Latency Reduction |
|---|---:|---:|---:|
| Initial paired RAG query | 13.16 s | 214.71 ms | 98.37% |
| Post-indexing mean | 6.35 s | 73.66 ms | 98.84% |

Fastest observed cache hit: **66.04 ms**.

The post-indexing experiment observed two fresh generations followed by two cache hits.

The reason for the second miss was not independently verified.

Manual checks confirmed:

- Changed Merkle root after indexing.
- Subsequent fresh RAG generation.
- Repeated-query cache hits.
- Successful requests during a Redis cache outage.
- Cleanup of one temporary file and its indexed chunk.
- Zero regenerated embeddings for 88 unchanged files.

The old cache entry's TTL was not independently checked, so the live experiment alone does not isolate version invalidation from expiration.

These are small local samples of backend pipeline latency, not end-to-end HTTP latency or production load tests.

### Day 11 — Asynchronous indexing benchmarks

| Metric | Observed Result |
|---|---:|
| Asynchronous submission latency | 238 ms |
| Queue waiting time, initial API experiment | 47.72 ms |
| Background worker execution, initial experiment | 18.57 s |
| Indexing pipeline execution, initial experiment | 8.36 s |
| Successful execution after database recovery | 12.68 s |
| Unchanged repository indexing | 6.16 s |
| Unchanged files detected | 96 |
| Stored code chunks after repeat indexing | 381 |
| Redundant embeddings generated | 0 |

The asynchronous submission returned in approximately 1.28% of the observed background execution duration.

This represents reduced client blocking time, not an improvement in the underlying indexing execution speed.

The worker execution duration can include initialization and other processing overhead outside the measured indexing pipeline.

### Day 11 — Failure and retry experiment

PostgreSQL was intentionally stopped to simulate a dependency outage.

| Attempt | Started | Failed | Approximate Duration |
|---|---|---|---:|
| Initial attempt | 07:28:34 | 07:28:56 | 22 s |
| Retry 1 | 07:28:56 | 07:29:05 | 9 s |
| Retry 2 | 07:29:05 | 07:29:14 | 9 s |

| Reliability Metric | Observed Result |
|---|---|
| Total execution attempts | 3 |
| Automatic retries | 2 |
| Failure lifecycle duration | 40.04 s |
| Job ID preserved across retries | Yes |
| Failed job registry entry | Confirmed |
| Remaining retries after failure | 0 |
| Sanitized API error | Confirmed |
| Successful execution after PostgreSQL restoration | Confirmed |
| Worker restart required | No |

The first attempt included embedding model initialization.

Subsequent attempts did not repeat the model-loading output, consistent with worker-local dependency reuse.

The exact model initialization latency was not independently isolated.

### Day 11 — Repeat indexing experiment

After restoring PostgreSQL and completing a new indexing job, another job was submitted without modifying repository files.

| Metric | Result |
|---|---:|
| Added files | 0 |
| Modified files | 0 |
| Deleted files | 0 |
| Unchanged files | 96 |
| Generated embeddings | 0 |
| Reused embeddings | 0 |
| Deleted chunks | 0 |
| Updated metadata | 0 |
| Indexing latency | 6.156 s |
| Stored chunks after execution | 381 |
| Retries consumed | 0 |
| Final job status | Completed |

The experiment confirmed that unchanged repository indexing avoids redundant embedding generation and chunk modifications.

The original pre-execution chunk count was not retained in the shared experiment output, so exact before-and-after count equality was not independently documented.

This experiment does not establish crash safety at every possible execution point or exactly-once job delivery.

## Testing

CodePilot uses Pytest, unittest.mock, and FastAPI TestClient for backend regression testing.

### Latest confirmed result

```text
187 passed
```

### Test progression

| Milestone | Passing Tests |
|---|---:|
| Day 3 — RAG | 50 |
| Day 4 — Incremental indexing | 61 |
| Day 7 — Inline completion | 83 |
| Day 8 — Agent execution | 113 |
| Day 9 — Safe editing | 144 |
| Day 10 — Redis caching | 158 |
| Day 11 — Background processing | 187 |

### Run the complete backend suite

From the repository root:

```powershell
python -m pytest backend/tests/ -q
```

### Run API tests

```powershell
python -m pytest backend/tests/test_api.py -v
```

### Run completion tests

```powershell
python -m pytest `
    backend/tests/test_completion_prompts.py `
    backend/tests/test_completion_service.py `
    backend/tests/test_completion_api.py -v
```

Coverage includes:

- FIM prompt construction.
- Whitespace preservation.
- Context limits.
- Completion concurrency rejection.
- Timeout handling.
- Lock release.
- HTTP status mapping.

Day 7 added 16 completion-related tests. The confirmed cumulative suite contained 83 tests.

### Run agent tests

```powershell
python -m pytest `
    backend/tests/test_tool_registry.py `
    backend/tests/test_repository_tools.py `
    backend/tests/test_agent_engine.py `
    backend/tests/test_agent_api.py -v
```

Day 8 added 30 tests covering:

- Tool registry validation.
- Repository tool execution.
- Path validation.
- Agent execution limits.
- Tool error handling.
- Agent API contracts.

### Run editing tests

```powershell
python -m pytest `
    backend/tests/test_proposal_service.py `
    backend/tests/test_diff_service.py `
    backend/tests/test_proposal_store.py `
    backend/tests/test_proposal_executor.py -v
```

Day 9 added 31 tests covering:

- Proposal validation.
- Unified diff generation.
- Approval enforcement.
- Concurrent execution claims.
- Stale hash detection.
- Duplicate apply requests.
- Partial execution failures.
- Rollback failure reporting.

### Run caching tests

```powershell
python -m pytest backend/tests/test_cache_service.py -v
```

Day 10 added 14 tests covering:

- Deterministic cache keys.
- Namespace separation.
- Repository version separation.
- Model identity.
- TTL validation.
- Cache operations.
- Disabled caching.
- Cache statistics.
- Redis connection failures.

Full automated search and RAG cache integration coverage is pending.

### Run background queue tests

```powershell
python -m pytest backend/tests/test_queue_service.py -v
```

Day 11 added 22 queue service tests covering:

- Queue initialization.
- Job submission.
- Retry configuration.
- Disabled retries.
- Invalid retry configuration.
- Queue count.
- Job retrieval.
- Missing jobs.
- Cross-queue job rejection.
- Job status mapping.
- Completed job results.
- Running job responses.
- Sanitized failed job responses.
- Connection cleanup.

### Run asynchronous API tests

```powershell
python -m pytest backend/tests/test_jobs_api.py -v
```

Day 11 added seven API tests covering:

- HTTP 202 job submission.
- Queue unavailability during submission.
- Running job status.
- Completed job status and result.
- Failed job status.
- Missing job handling.
- Queue unavailability during status retrieval.

Day 11 added 29 automated tests, bringing the confirmed regression suite to 187 passing tests.

### Testing strategy

Unit tests mock external dependencies to verify application behavior without requiring live PostgreSQL, Redis, or Ollama instances.

API tests verify request validation, serialization, dependency invocation, and error handling.

Mocked API tests do not exercise actual lifespan startup or live dependency behavior.

Manual integration experiments complement automated tests by exercising the real local infrastructure.

Temporary demonstration scripts are not required to run the automated test suite.

### Manual indexing integration checks

- [x] Initial repository indexing
- [x] Unchanged repository detection
- [x] New file indexing
- [x] Modified function indexing
- [x] Metadata-only line number updates
- [x] Deleted file cleanup
- [x] Selective embedding regeneration

### Manual caching integration checks

- [x] Query embedding caching implementation
- [x] Repeated RAG query cache hits
- [x] Repository version changes after indexing
- [x] Fresh generation following repository changes
- [x] Graceful fallback during Redis cache outage
- [x] Temporary source file cleanup

The manual experiment did not independently isolate every cache layer or distinguish old-entry expiration from version invalidation.

### Manual background processing checks

- [x] Redis queue connectivity
- [x] Queued job persistence across a normal Redis restart
- [x] Background worker execution
- [x] Lazy dependency initialization
- [x] Asynchronous job submission
- [x] Job status polling
- [x] Completed result retrieval
- [x] PostgreSQL connection failure detection
- [x] Automatic retries
- [x] Job ID preservation across retries
- [x] Retry exhaustion
- [x] Failed job registry verification
- [x] Sanitized failure response
- [x] Successful execution after database restoration
- [x] Unchanged repository repeat execution
- [x] Zero redundant embeddings during unchanged indexing

### Extension integration checklist

The development session verified backend connectivity, semantic search, chat generation, latency rendering, and clickable search source navigation.

Use the following checklist when testing a new build:

- [ ] Backend connection and reconnection
- [ ] Repository indexing statistics
- [ ] Semantic search results and similarity scores
- [ ] Search source navigation and correct line selection
- [ ] RAG chat response and latency metrics
- [ ] Valid chat citation navigation when citations are available
- [ ] Missing or invalid citation warning
- [ ] Loading state and keyboard behavior
- [ ] Rejection of invalid paths and line ranges
- [ ] Inline ghost-text suggestions
- [ ] Tab acceptance
- [ ] Cancellation during rapid typing
- [ ] Stale suggestion rejection

Day 7 manual integration checks confirmed ghost-text suggestions, Tab acceptance, stale suggestion rejection during rapid typing, suggestions across different functions, and continued RAG chat functionality.

Extension integration checks are manual and are not included in the 187 passing backend tests.

Automated extension tests and comprehensive negative-path security testing remain pending.

## Design Decisions

| Decision | Rationale |
|---|---|
| Local LLM inference | Avoid paid inference APIs and external source-code transmission during normal local inference |
| AST-based chunking | Preserve meaningful Python code boundaries |
| pgvector | Combine relational metadata and vector retrieval |
| HNSW | Support efficient approximate nearest-neighbor search |
| Merkle trees | Detect repository content changes |
| Stable chunk IDs | Support selective updates and prevent duplicate chunk records |
| Shared database transactions | Keep vector data and repository snapshots consistent |
| Advisory locking | Serialize cooperating indexing operations |
| Separate completion model | Reduce inline suggestion latency |
| Read-only agent tools | Limit agent execution privileges |
| Explicit human approval | Prevent autonomous file modifications |
| Multi-level caching | Avoid redundant embedding, retrieval, and generation work |
| Merkle-versioned cache keys | Make previous repository-version results unreachable through current keys |
| Separate Redis instances | Isolate disposable cache data from persistent task data |
| Background workers | Reduce client blocking during indexing |
| Bounded retries | Recover from some temporary failures without infinite retry loops |
| Sanitized errors | Avoid exposing internal exception details to API clients |
| Mocked regression tests | Verify application behavior without requiring live external services |

## Current Limitations

### Repository indexing

- Python-only source parsing.
- Single-repository indexing per database.
- Full file scanning and hashing remain necessary.
- Recursive Merkle subtree optimization is not implemented.
- Filesystem watchers are not implemented.
- Embedding model changes require rebuilding the index.
- Repository scanning can be slow.
- Source changes require reindexing before semantic retrieval reflects them.
- Comprehensive automated transaction and concurrency integration tests are pending.

### RAG and model inference

- Approximate token budgeting.
- Citation identifier validation does not establish semantic faithfulness.
- Retrieved chunks passing a similarity threshold are not necessarily relevant.
- Stateless chat.
- No streaming responses.
- Limited prompt injection mitigation.
- Formal retrieval and generation quality evaluation is pending.
- Observed extension chat backend latency of 45–56 seconds requires investigation.
- Competing local model workloads can increase latency and memory pressure.

### API and security

- Localhost-only development configuration.
- No authentication or authorization.
- No API rate limiting.
- Health endpoint does not verify dependency readiness.
- Raw source code is stored locally in PostgreSQL.
- Repository files may contain secrets.
- Path validation is not a complete filesystem sandbox.
- Production-grade secret management is pending.
- Comprehensive negative-path security testing is pending.
- Shared concurrency protection across chat, agent, and completion services is pending.

### VS Code extension

- Requires one local workspace matching the indexed repository.
- Arbitrary workspace indexing is not implemented.
- No persistent extension chat history.
- No Marketplace release.
- No agent UI integration.
- No editing approval UI.
- Background indexing submission and polling are not integrated into the extension.

### Inline completion

- Python-only completion.
- The 32-token generation budget can truncate suggestions.
- Generated code is not syntax-validated.
- Client cancellation does not reliably propagate to synchronous backend inference.
- Overlapping requests can return HTTP 429.
- No completion response cache or retry mechanism.
- Cold starts and competing workloads can increase latency.

### Agent execution

- Tool selection and answer faithfulness are imperfect.
- Reference search uses textual matching rather than semantic dependency analysis.
- Context limits are character-based rather than exact token limits.
- Duplicate tool calls are not prevented.
- Malformed tool responses are not comprehensively handled.
- No global agent execution deadline.
- No agent concurrency guard.
- No automatic file writes or terminal execution.

### Human-in-the-loop editing

- Proposals and backups are stored in memory.
- Process restarts lose proposal and rollback state.
- No durable crash recovery.
- No multi-file atomic transaction.
- No distributed locking.
- External filesystem edits can race with validation and replacement.
- Encoding declarations and newline preservation need further validation.
- AST validation does not establish semantic correctness.
- Editing accepts manually supplied replacements.
- LLM-generated edits are not connected.
- Editing API and extension integration are pending.
- Automatic re-indexing after applying edits is pending.
- Manual editing demonstrations remain unconfirmed.

### Caching

- Exact-query caching rather than semantic caching.
- No cache stampede protection.
- No circuit breaker.
- Cache metrics are process-local.
- Repository version checks provide best-effort consistency rather than strict transactional reads.
- Model revisions under unchanged names are not automatically detected.
- Old cache entries remain until TTL expiration or eviction.
- CLI requests do not use the shared API cache.
- Full automated cache integration coverage is pending.

### Background processing

- Single background worker in the documented development configuration.
- Immediate retries without exponential backoff or jitter.
- Retry policies do not distinguish transient and permanent failures.
- Duplicate job submissions are not prevented.
- Exactly-once job execution is not guaranteed.
- Exhausted failed jobs are not automatically restarted after dependency recovery.
- No job cancellation API.
- No job priority scheduling.
- No distributed worker autoscaling.
- No comprehensive automated crash recovery testing.
- Redis AOF persistence can lose recent writes during abrupt failures.
- The queue memory limit can cause new writes to be rejected.
- Windows SimpleWorker provides weaker execution isolation and heartbeat behavior than conventional production workers.
- Execution timeouts may not interrupt every blocking native operation.
- API and worker processes may maintain separate embedding model instances.
- Job submission and status endpoints do not enforce authentication or ownership.
- Default RQ serialization requires a trusted queue environment.
- Background execution reduces client blocking but does not eliminate shared CPU, RAM, or GPU contention.

### Performance evaluation

- Measurements use small local development samples.
- No production load testing.
- No formal P50, P95, or P99 latency evaluation.
- No verified production SLA.
- No comprehensive RAG evaluation dataset.
- No controlled full-indexing versus incremental-indexing benchmark.
- Formal quality and performance benchmarking is pending.

## Roadmap

### Foundation

- [x] Day 1 — Repository scanning and AST indexing
- [x] Day 2 — Embeddings and persistent vector search
- [x] Day 3 — RAG and local LLM integration
- [x] Day 4 — Incremental indexing and Merkle trees

### Application Integration

- [x] Day 5 — FastAPI backend
- [x] Day 6 — VS Code extension
- [x] Day 7 — Fill-in-the-middle code completion

### Agentic Capabilities

- [x] Day 8 — Agent architecture and tool calling
- [x] Day 9 — Multi-file editing and approval workflows

### Performance and Reliability

- [x] Day 10 — Redis and multi-level caching
- [x] Day 11 — Asynchronous workers and retry policies
- [ ] Day 12 — Security and reliability

### Evaluation and Finalization

- [ ] Day 13 — RAG evaluation and benchmarking
- [ ] Day 14 — Documentation, final integration, and demonstration

**Current implementation progress: 11 of 14 planned development days.**

## Inspiration

Inspired by *System Design for the LLM Era: Patterns and Principles for Production-Grade AI Architecture* by Sampriti Mitra.

CodePilot is an independent hands-on implementation exploring AI-native IDE architecture, local inference, retrieval systems, incremental synchronization, agentic workflows, caching, background processing, and reliability engineering.

## Author

**Akash Kute**

- Portfolio: https://www.akashkute.com
- GitHub: https://github.com/akashkuteX
- LinkedIn: https://www.linkedin.com/in/akash-kute

---

CodePilot is under active development.

Built with open-source tools and local infrastructure, without paid LLM APIs.
