# Repository Intelligence, Retrieval and RAG

## Overview

CodePilot transforms Python repositories into searchable code chunks and uses retrieved source context to generate repository-aware answers.

The pipeline consists of two independent workflows:

- Indexing: transform repository source code into persistent searchable representations.
- Query processing: retrieve relevant chunks and optionally generate an answer.

## Repository Indexing

```mermaid
flowchart LR
    A[Repository] --> B[Source Scanner]
    B --> C[AST Parser]
    C --> D[Code Chunks]
    D --> E[Secret Redaction]
    E --> F[Content Hashing]
    F --> G[Embedding Service]
    G --> H[(PostgreSQL)]
```

### Source Discovery

The scanner discovers supported Python files while excluding irrelevant directories, sensitive files, and evaluation artifacts.

Common exclusions include virtual environments, Git metadata, dependency directories, build artifacts, and credential files.

### AST-Based Chunking

Python's Abstract Syntax Tree provides structural boundaries for code chunks.

Supported chunk types include:

- Top-level functions.
- Asynchronous functions.
- Classes.
- Direct class methods.

Structural chunking preserves meaningful code units and source locations rather than splitting files exclusively by character or token count.

Class and method chunks can overlap. The RAG context builder handles overlapping source ranges to reduce redundant context.

### Chunk Representation

| Field | Purpose |
|---|---|
| `chunk_id` | Stable chunk identity |
| `file_path` | Repository-relative source path |
| `symbol_name` | Function, class, or method identity |
| `chunk_type` | Structural code category |
| `start_line` | First source line |
| `end_line` | Last source line |
| `code` | Redacted source content |
| `content_hash` | SHA-256 fingerprint of stored code |
| `embedding` | Dense vector representation |
| `search_vector` | Generated PostgreSQL full-text representation |

Chunk identity is derived from the relative file path, chunk type, and symbol name.

Content hashes are independent of source line positions. This allows metadata-only changes without regenerating embeddings.

## Incremental Synchronization

CodePilot uses deterministic repository snapshots and Merkle trees to identify changes between indexing operations.

```mermaid
flowchart TD
    A[Scan and Hash Files] --> B[Construct Merkle Snapshot]
    B --> C{Synchronization Required?}

    C -->|No| D[Return Unchanged Result]
    C -->|Yes| E[Identify Affected Files]

    E --> F[Parse Changed Files]
    F --> G[Compare Chunk Identities and Hashes]

    G --> H{Content Changed?}
    H -->|Yes| I[Generate Embedding]
    H -->|No| J[Reuse Embedding]

    J --> K[Update Metadata if Required]
    E --> L[Identify Stale Chunks]

    I --> M[Database Transaction]
    K --> M
    L --> M

    M --> N[Apply Chunk Changes]
    N --> O[Save Repository Snapshot]
    O --> P[Commit]
```

### Synchronization Behavior

| Repository Change | Indexing Action |
|---|---|
| Added file | Parse and embed new chunks |
| Modified function | Regenerate affected embeddings |
| Unchanged function | Reuse existing embedding |
| Shifted source lines | Update metadata |
| Deleted function or file | Remove stale chunks |
| Unchanged repository | Skip chunk processing and embedding generation |
| Redaction policy change | Perform policy-aware synchronization |

Files are scanned and hashed in deterministic order. Merkle roots provide a compact representation of repository state.

The current implementation still scans and hashes files during synchronization. Filesystem watchers and incremental Merkle subtree updates are not implemented.

### Transactional Consistency

Repository snapshot updates, vector UPSERT operations, stale chunk removal, and metadata changes are committed together.

Before committing, the indexer checks whether the repository changed during processing.

Advisory transaction locking prevents cooperating indexing operations from modifying the indexed state concurrently.

## Embedding Generation

CodePilot uses Sentence Transformers with the `all-MiniLM-L6-v2` model.

| Parameter | Configuration |
|---|---|
| Dimensions | 384 |
| Batch size | 32 |
| Normalization | Enabled |
| Similarity metric | Cosine similarity |

Embeddings represent semantic relationships between source code and natural-language queries.

Batch encoding reduces repeated model invocation overhead during indexing.

Query embeddings can be cached independently of repository versions because they depend on the query and embedding configuration rather than the indexed source state.

## Semantic Retrieval

Semantic retrieval converts a user query into a normalized vector and searches stored code embeddings.

PostgreSQL pgvector provides cosine-distance operations.

Cosine similarity is calculated from cosine distance:

`similarity = 1 - cosine_distance`

Semantic retrieval can identify conceptually related code even when the query does not contain the exact source identifier.

The database schema defines an HNSW index using pgvector's `vector_cosine_ops` operator class, with `m=16` and `ef_construction=64`, to support approximate nearest-neighbor retrieval with cosine distance. PostgreSQL may choose an exact scan for smaller datasets based on its query planner.

## Lexical Retrieval

Lexical retrieval uses PostgreSQL full-text search to identify source code through textual matches.

A generated `TSVECTOR` column contains normalized source identifiers, file paths, and code content.

| Search Field | Weight |
|---|---|
| Symbol name | A |
| File path | B |
| Source code | C |

A GIN index supports full-text candidate retrieval.

### Identifier-Aware Normalization

CodePilot normalizes common identifier conventions:

| Original | Normalized |
|---|---|
| `get_chunk_metadata` | get chunk metadata |
| `PersistentSearchEngine` | persistent search engine |
| `vector_repository.py` | vector repository py |

Single identifier queries use conjunctive matching. Natural-language queries remove common stop words and use disjunctive matching.

For example:

`How does incremental indexing work?`

becomes:

`incremental | indexing | work`

This improves lexical coverage but can also introduce unrelated matches.

## Hybrid Retrieval

Hybrid retrieval combines semantic and lexical candidates using Reciprocal Rank Fusion.

```mermaid
flowchart TD
    Q[User Query] --> E[Query Embedding]
    Q --> N[Lexical Normalization]

    E --> S[Semantic Search]
    N --> L[Full-Text Search]

    S --> F[Reciprocal Rank Fusion]
    L --> F

    F --> D[Deduplicate by Chunk ID]
    D --> R[Ranked Top-K Results]
```

### Reciprocal Rank Fusion

For a chunk appearing in multiple retrieval rankings:

`RRF score = sum(1 / (c + rank))`

Where:

- `c` is the rank constant.
- `rank` is the chunk's one-based position in a retrieval ranking.

CodePilot uses equal-weight fusion with a rank constant of 60.

RRF avoids directly combining cosine similarity and lexical relevance scores, which have different numerical meanings and distributions.

### Candidate Selection

The candidate limit for each retrieval method is:

`candidate_k = max(20, top_k * 4)`

| Requested Results | Semantic Candidates | Lexical Candidates |
|---:|---:|---:|
| 3 | 20 | 20 |
| 5 | 20 | 20 |
| 10 | 40 | 40 |

Retrieving a larger candidate pool allows fusion to promote chunks that are supported by both retrieval methods.

### Retrieval Configuration

Set the retrieval strategy in `.env`:

```dotenv
SEARCH_MODE=hybrid
```

Use `SEARCH_MODE=semantic` for semantic-only retrieval.

The search engine defaults to semantic retrieval when no mode is explicitly configured.

Semantic result scores represent cosine similarity. Hybrid result scores represent RRF ranking values. They are