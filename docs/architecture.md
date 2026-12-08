# System Architecture

## Overview

CodePilot is a local-first AI coding assistant designed to provide repository-aware assistance without relying on hosted LLM APIs.

The system separates repository indexing, retrieval, inference, background processing, and developer-facing interfaces into independently managed components.

## Design Goals

- Minimize redundant computation during repository synchronization.
- Retrieve relevant source code using semantic and lexical signals.
- Provide repository-grounded answers with source references.
- Support interactive code completion using lightweight local models.
- Enable controlled agentic repository investigation.
- Maintain explicit human approval boundaries for file modifications.
- Operate on consumer-grade hardware using local infrastructure.

## System Architecture

```mermaid
flowchart TD
    subgraph Clients
        VS[VS Code Extension]
        CLI[Command Line Interface]
        HTTP[REST API Clients]
    end

    subgraph Application
        API[FastAPI]
        IDX[Incremental Indexer]
        RET[Retrieval Engine]
        RAG[RAG Engine]
        AG[Agent Engine]
        FIM[Completion Service]
        EDIT[Editing Services]
        EMB[Embedding Service]
        TOOLS[Repository Tools]
    end

    subgraph Infrastructure
        DB[(PostgreSQL + pgvector)]
        CACHE[(Redis Cache)]
        QUEUE[(Redis Job Queue)]
        WORKER[RQ Worker]
        LLM[Ollama]
        FS[Local Repository]
    end

    VS --> API
    HTTP --> API

    CLI --> IDX
    CLI --> RET
    CLI --> RAG

    API --> IDX
    API --> RET
    API --> RAG
    API --> AG
    API --> FIM
    API --> QUEUE

    QUEUE --> WORKER
    WORKER --> IDX

    IDX --> FS
    IDX --> EMB
    IDX --> DB

    RET --> EMB
    RET --> DB
    RET --> CACHE

    EMB --> CACHE

    RAG --> RET
    RAG --> CACHE
    RAG --> LLM

    AG --> TOOLS
    AG --> LLM
    TOOLS --> RET
    TOOLS --> FS

    FIM --> LLM
    EDIT --> FS
```

The diagram represents logical component relationships. The CLI uses backend services directly rather than routing all requests through FastAPI. Shared Redis caching is currently associated with the API service configuration.

The editing subsystem is independent of the agent and is not exposed through the current REST API or extension.

## Component Responsibilities

| Component | Responsibility |
|---|---|
| FastAPI | Request validation, authentication, rate limiting, and service orchestration |
| Incremental Indexer | Repository synchronization and selective embedding generation |
| Embedding Service | Dense vector generation and normalization |
| Retrieval Engine | Semantic search, lexical search, and rank fusion |
| RAG Engine | Context construction, generation, and citation validation |
| Agent Engine | Bounded model-driven tool execution |
| Completion Service | Fill-in-the-middle code generation |
| Editing Services | Proposal validation, approval, and controlled file replacement |
| PostgreSQL | Code chunks, embeddings, lexical indexes, and repository snapshots |
| Redis Cache | Disposable cached computation results |
| Redis Queue | Persistent background job processing |
| RQ Worker | Independent execution of indexing jobs |
| Ollama | Local model inference |
| VS Code Extension | Chat, search, source navigation, and inline completion |

## Repository Synchronization

```mermaid
sequenceDiagram
    participant C as Client
    participant I as Incremental Indexer
    participant F as Local Filesystem
    participant E as Embedding Service
    participant P as PostgreSQL

    C->>I: Synchronize repository
    I->>F: Scan and hash source files
    I->>P: Read previous snapshot
    I->>I: Compare repository fingerprints

    alt Repository unchanged
        I-->>C: Return unchanged result
    else Repository changed
        I->>F: Parse affected files
        I->>P: Read existing chunk metadata
        I->>I: Identify changed and stale chunks
        I->>E: Generate required embeddings
        E-->>I: Normalized vectors
        I->>F: Verify repository snapshot
        I->>P: Apply chunk changes and save snapshot
        I->>P: Commit transaction
        I-->>C: Return synchronization metrics
    end
```

Vector changes and repository snapshot updates are committed in the same PostgreSQL transaction.

A PostgreSQL advisory transaction lock serializes cooperating indexing operations. Stable chunk identifiers and content hashes allow unchanged embeddings to be reused.

## Query Processing

```mermaid
sequenceDiagram
    participant C as Client
    participant A as API
    participant R as RAG Engine
    participant S as Retrieval Engine
    participant P as PostgreSQL
    participant L as Ollama

    C->>A: Repository question
    A->>A: Authenticate and enforce rate limit
    A->>R: Process question
    R->>R: Check repository version and cache

    alt Eligible cached response
        R-->>A: Cached answer
    else Cache miss
        R->>S: Retrieve relevant chunks
        S->>P: Search indexed code
        P-->>S: Ranked candidates
        S-->>R: Retrieval results
        R->>R: Filter and construct context
        R->>L: Generate grounded answer
        L-->>R: Answer with citations
        R->>R: Validate citations
        R->>R: Cache eligible response
        R-->>A: Answer, sources, and metrics
    end

    A-->>C: Response
```

Search requests return ranked source chunks without invoking the generation model. Chat requests add context construction and LLM inference.

## Model Selection

| Workload | Model | Purpose |
|---|---|---|
| Embeddings | all-MiniLM-L6-v2 | Normalized 384-dimensional vectors |
| Repository chat | Qwen2.5-Coder 3B | Context-aware code explanation |
| Inline completion | Qwen2.5-Coder 0.5B Base | Lightweight FIM generation |
| Agent execution | Qwen3 1.7B | Native tool calling |

Separate models allow each workload to use an appropriate inference configuration.

## Architectural Decisions

| Decision | Rationale | Trade-off |
|---|---|---|
| Local inference | Avoid paid inference APIs and external source-code transmission | Limited by local hardware |
| PostgreSQL and pgvector | Combine relational metadata and vector retrieval | Database dependency |
| PostgreSQL full-text search | Add lexical retrieval without another search service | Limited code-specific ranking sophistication |
| Merkle-based synchronization | Detect repository changes and reuse embeddings | Files still require scanning and hashing |
| Reciprocal Rank Fusion | Combine independent retrieval rankings | Can reduce first-result ranking quality |
| Separate Redis instances | Isolate disposable caching from persistent jobs | Additional local resource usage |
| Background workers | Reduce client blocking during indexing | Additional process management |
| Human-approved editing | Restrict unauthorized file modifications | Additional approval and validation steps |

## Consistency and Failure Boundaries

- Repository snapshots and indexed chunk updates share a database transaction.
- Search and RAG cache entries are associated with indexed repository versions.
- Background jobs support bounded retries and safe repeat indexing.
- Dependency readiness is distinct from application liveness.
- Agent tools cannot execute shell commands or automatically modify files.
- Editing operations validate original file hashes before replacement.

These mechanisms improve reliability but do not establish distributed transactional consistency, exactly-once execution, or comprehensive crash recovery.

## Deployment Topology

The documented deployment uses one local machine running:

- FastAPI application process.
- Optional RQ background worker.
- PostgreSQL with pgvector.
- Redis cache instance.
- Redis queue instance.
- Ollama inference service.
- VS Code extension development host.

PostgreSQL and Redis run through Docker Compose. Python application services and Ollama run locally.

## Source Organization

| Directory | Responsibility |
|---|---|
| `backend/app/api/` | API contracts and dependencies |
| `backend/app/indexing/` | Repository scanning, chunking, and synchronization |
| `backend/app/embeddings/` | Embedding generation |
| `backend/app/retrieval/` | Semantic and hybrid retrieval |
| `backend/app/storage/` | Database access and snapshots |
| `backend/app/llm/` | Local model integration |
| `backend/app/rag/` | Context construction and answer generation |
| `backend/app/completion/` | FIM completion |
| `backend/app/agent/` | Agent execution and tools |
| `backend/app/editing/` | Controlled editing workflows |
| `backend/app/caching/` | Cache operations and versioning |
| `backend/app/jobs/` | Background job processing |
| `backend/app/evaluation/` | Quality and performance evaluation |
| `backend/tests/` | Automated backend tests |
| `extension/` | VS Code integration |

## Related Documentation

- [Retrieval and RAG](retrieval.md)
- [Agent and Editing](agent.md)
- [Infrastructure](infrastructure.md)
- [Security](security.md)
- [Evaluation](evaluation.md)