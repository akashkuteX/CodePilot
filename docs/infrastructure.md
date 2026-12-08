# Infrastructure and Reliability

## Overview

CodePilot uses local infrastructure to support persistent repository indexing, reusable computation, background processing, and dependency monitoring.

The infrastructure consists of PostgreSQL, two Redis instances, an RQ worker, and Ollama.

## Infrastructure Topology

```mermaid
flowchart TD
    API[FastAPI Backend] --> DB[(PostgreSQL)]
    API --> CACHE[(Redis Cache)]
    API --> QUEUE[(Redis Job Queue)]
    API --> OLLAMA[Ollama]

    QUEUE --> WORKER[RQ Worker]
    WORKER --> DB
    WORKER --> EMB[Embedding Model]
    WORKER --> FS[Repository Filesystem]

    CLI[CLI] --> DB
    CLI --> OLLAMA
```

PostgreSQL and Redis run through Docker Compose. The backend, worker, and Ollama run as local processes.

## PostgreSQL Storage

PostgreSQL stores:

- Source code chunks.
- Dense vector embeddings.
- Generated full-text search vectors.
- Repository snapshots.
- Chunk metadata and content hashes.

Vector storage uses pgvector. Lexical retrieval uses PostgreSQL full-text search and GIN indexing.

Repository snapshot updates and chunk modifications share a database transaction.

PostgreSQL advisory transaction locking serializes cooperating indexing operations.

The current deployment assumes one indexed repository per dedicated database.

## Multi-Level Caching

CodePilot uses Redis to reduce repeated computation across three cache layers.

| Layer | Cached Data | TTL |
|---|---|---|
| Embedding | Normalized query vectors | 24 hours |
| Retrieval | Ranked search results | 10 minutes |
| RAG | Eligible generated answers | 5 minutes |

### Cache Processing

```mermaid
flowchart TD
    Q[Repository Question] --> V[Read Indexed Repository Version]
    V --> R{RAG Cache Hit?}

    R -->|Yes| A[Return Cached Answer]
    R -->|No| S{Retrieval Cache Hit?}

    S -->|Yes| C[Construct Context]
    S -->|No| E{Embedding Cache Hit?}

    E -->|No| M[Generate Query Embedding]
    E -->|Yes| H[Configured Retrieval]
    M --> H

    H --> C
    C --> L[Generate Answer]
    L --> T[Validate Citations]
    T --> W[Cache Eligible Response]
    W --> A
```

### Cache Key Design

Cache keys use deterministic serialization and SHA-256 hashing.

```text
codepilot:v1:<namespace>:<sha256_digest>
```

Relevant cache key inputs include:

- Query content.
- Repository identity and indexed version.
- Embedding model and dimensions.
- Retrieval mode and algorithm version.
- Requested result count.
- Generation model and prompt configuration.
- Relevance filtering configuration.

Embedding cache entries are independent of repository versions.

Retrieval and RAG entries depend on the indexed repository state.

Semantic and hybrid retrieval use distinct cache configurations to prevent incompatible result reuse.

### Version-Based Invalidation

Repository synchronization updates the stored repository snapshot.

When the indexed repository version changes, subsequent retrieval and RAG requests generate different cache keys.

Previous-version entries become unreachable through the new version and eventually expire or are evicted.

This avoids scanning Redis to explicitly delete every repository-dependent entry.

Version checks before cache reuse and storage reduce stale-result risks during concurrent indexing.

Unindexed filesystem changes are not automatically reflected in the indexed version.

### RAG Cache Eligibility

Generated responses are eligible for caching when:

- Retrieved context is nonempty.
- At least one valid citation identifier exists.
- No invalid citation identifiers exist.
- The indexed repository version remains unchanged during processing.

Citation identifier validation does not establish factual accuracy.

### Cache Failure Handling

Cache operations are designed to fall back to normal computation when Redis cache access fails.

However, protected API endpoints also depend on Redis-backed rate limiting. If the shared Redis instance is unavailable, rate-limit enforcement can reject requests with HTTP 503.

Cache failure tolerance does not mean the entire API remains available during every Redis outage.

Cache statistics are thread-safe and process-local.

The CLI does not currently use the shared API cache configuration.

## Asynchronous Background Processing

Repository indexing can be submitted as an asynchronous job through the REST API.

```mermaid
sequenceDiagram
    participant C as Client
    participant A as FastAPI
    participant R as Redis Queue
    participant W as RQ Worker
    participant P as PostgreSQL

    C->>A: POST /index/async
    A->>R: Enqueue indexing job
    R-->>A: Job ID
    A-->>C: HTTP 202 Accepted

    W->>R: Retrieve job
    W->>W: Initialize or reuse dependencies
    W->>P: Execute incremental indexing

    C->>A: GET /jobs/{job_id}
    A->>R: Retrieve status
    R-->>A: Running
    A-->>C: Job status

    P-->>W: Commit result
    W->>R: Store completed result

    C->>A: GET /jobs/{job_id}
    A->>R: Retrieve result
    R-->>A: Completed
    A-->>C: Job result
```

Asynchronous submission reduces client blocking time. It does not inherently accelerate the underlying indexing workload.

## Separate Redis Instances

Caching and job processing have different durability requirements.

| Property | Cache Redis | Queue Redis |
|---|---|---|
| Container | codepilot-redis | codepilot-redis-queue |
| Host port | 6379 | 6380 |
| Memory limit | 128 MB | 128 MB |
| Eviction policy | allkeys-lru | noeviction |
| Persistence | Disabled | AOF |
| Persistent volume | No | Yes |
| Purpose | Cached computation and rate limiting | Background jobs |

Cache entries can be recomputed after eviction.

Queued jobs should not be silently evicted to accommodate new cache entries.

The queue instance uses `noeviction`, causing memory-growing writes to fail when its configured limit is reached.

AOF persistence uses `appendfsync everysec`. This improves durability but does not guarantee zero data loss during abrupt failures.

## Job Lifecycle

```mermaid
stateDiagram-v2
    [*] --> Queued
    Queued --> Running
    Running --> Completed: Success
    Running --> Queued: Retry available
    Running --> Failed: Retries exhausted
    Completed --> [*]
    Failed --> [*]
```

The API maps RQ's internal `started` status to `running` and `finished` status to `completed`.

A successful status retrieval can return HTTP 200 even when the background job itself failed.

## Job Configuration

| Parameter | Default |
|---|---|
| Queue name | indexing |
| Execution timeout | 600 seconds |
| Successful result retention | 3,600 seconds |
| Failed job retention | 86,400 seconds |
| Maximum automatic retries | 2 |
| Maximum execution attempts | 3 |
| Retry strategy | Immediate |

Maximum execution attempts equal one initial attempt plus the configured retry count.

## Worker Architecture

| Component | Responsibility |
|---|---|
| `connection.py` | Redis queue connection |
| `queue_service.py` | Submission, status retrieval, and retry configuration |
| `tasks.py` | Indexing execution and dependency initialization |
| `worker.py` | Background worker lifecycle |

Worker dependencies are initialized lazily and reused within the worker process.

The API and worker may maintain separate embedding model instances.

The Windows-compatible development worker uses RQ SimpleWorker with TimerDeathPenalty.

This provides weaker execution isolation and heartbeat behavior than conventional process-isolated workers.

## Safe Repeat Execution

Indexing jobs can execute multiple times because of retries or explicit resubmission.

CodePilot maintains the intended indexed state through:

- Deterministic chunk identities.
- Content hash comparison.
- Merkle-based change detection.
- PostgreSQL UPSERT operations.
- Shared database transactions.
- Advisory transaction locking.

Unchanged repositories skip redundant embedding generation.

These mechanisms do not provide exactly-once execution or duplicate job submission prevention.

## Failure Recovery

When an indexing job fails, RQ retries it while retry attempts remain.

After retries are exhausted, the job enters the failed job registry.

The API returns sanitized failure messages rather than internal exception details.

The current implementation retries job exceptions without distinguishing transient and permanent failures.

Exponential backoff and jitter are not implemented.

Restoring an unavailable dependency allows new jobs to succeed but does not automatically restart jobs that have exhausted their retries.

## Health and Readiness

| Endpoint | Responsibility |
|---|---|
| `GET /health` | Application liveness |
| `GET /ready` | Dependency connectivity |

Readiness checks run concurrently against:

- PostgreSQL.
- Cache Redis.
- Queue Redis.
- Ollama.

The readiness endpoint returns HTTP 200 when all checks pass and HTTP 503 otherwise.

Connectivity checks do not establish model availability, inference quality, database