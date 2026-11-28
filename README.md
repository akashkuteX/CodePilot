# CodePilot — AI-Native Coding Assistant

CodePilot is a local-first, repository-aware AI coding assistant that combines semantic code search, Retrieval-Augmented Generation (RAG), incremental indexing, and local LLM inference to provide context-aware assistance directly from a developer's codebase.

Built using open-source tools and local infrastructure, without paid LLM APIs.

## Features

- Python AST-based code parsing and deterministic chunk identifiers.
- Semantic code search using Sentence Transformers, pgvector, and HNSW.
- Incremental indexing using Merkle trees and SHA-256 content hashes.
- Selective embedding regeneration, stale chunk removal, and metadata-only updates.
- Atomic synchronization of repository snapshots and vector data.
- Repository-aware RAG with relevance filtering, context deduplication, and token budgeting.
- Local LLM inference through Ollama and Qwen2.5-Coder.
- Source citations, citation identifier validation, and latency metrics.
- Interactive CLI and automated regression tests.

## Architecture

```mermaid
flowchart TD
    A[Source Repository] --> B[Merkle Snapshot and Change Detection]
    B --> C[AST Chunking and Content Hash Comparison]
    C --> D[Selective Embedding Generation]
    D --> E[(PostgreSQL + pgvector)]
    C -->|Metadata and stale chunks| E
    F[User Query] --> G[Query Embedding]
    G --> H[Semantic Retrieval]
    E --> H
    H --> I[Context and Prompt Builder]
    I --> J[Ollama - Qwen2.5-Coder]
    J --> K[Citation Validator]
    K --> L[Answer + Sources + Metrics]
```

Incremental indexing compares repository fingerprints, processes affected files, and regenerates embeddings only for new or modified chunks. Vector changes and snapshots are committed in a shared database transaction. Unchanged repositories skip chunk processing and embedding generation.

## Technology Stack

| Component | Technology |
|---|---|
| Language and parsing | Python, AST |
| Embeddings | all-MiniLM-L6-v2 (384 dimensions) |
| Database | PostgreSQL 16, pgvector |
| Vector search | HNSW, cosine similarity |
| Change detection | Merkle trees, SHA-256 |
| Local inference | Ollama, Qwen2.5-Coder 3B |
| HTTP client | HTTPX |
| Infrastructure | Docker Compose |
| Testing | Pytest, unittest.mock |

## Project Structure

```text
CodePilot/
├── backend/
│   ├── app/
│   │   ├── indexing/     # AST parsing, snapshots, incremental indexing
│   │   ├── embeddings/   # Embedding generation and similarity
│   │   ├── retrieval/    # Semantic search
│   │   ├── storage/      # Vector storage, snapshots and SQL schema
│   │   ├── llm/          # Local model inference
│   │   └── rag/          # Context, prompts, orchestration and citations
│   ├── tests/
│   └── requirements.txt
├── cli.py
├── docker-compose.yml
├── .env.example
└── README.md
```

## Getting Started

**Prerequisites:** Python 3.10+, Git, Docker Desktop, and Ollama. A GPU is optional but recommended.

### 1. Clone and install

Windows PowerShell:

```powershell
git clone https://github.com/akashkuteX/CodePilot.git
cd CodePilot
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r backend/requirements.txt
pip install pytest
```

### 2. Configure the environment

```powershell
Copy-Item .env.example .env
```

Set `POSTGRES_PASSWORD` to a local password in `.env`. Default database settings use `127.0.0.1:5433`, database and user `codepilot`. The default Ollama endpoint is `http://localhost:11434`.

Never commit `.env` or credentials.

### 3. Start the database and model

```powershell
docker compose up -d
Get-Content backend/app/storage/schema.sql -Raw | docker exec -i codepilot-postgres psql -v ON_ERROR_STOP=1 -U codepilot -d codepilot
ollama pull qwen2.5-coder:3b
```

Ensure Ollama is running. The embedding model downloads automatically on first initialization.

## CLI Usage

```powershell
# Index or synchronize the repository
python cli.py index --path .

# Count stored chunks
python cli.py count

# Search the codebase
python cli.py search --query "How are embeddings generated?" --top-k 5

# Ask a repository-aware question
python cli.py chat --query "How does incremental indexing work?" --metrics

# Start interactive chat
python cli.py chat
```

Type `exit` or `quit` to end interactive chat. Repeating the index command synchronizes changes rather than rebuilding every embedding.

**Note:** Use a dedicated database for a single repository. Initial synchronization can remove stale existing chunks; do not reuse a database containing another project's index.

## Performance

Preliminary measurements on Windows 11 with an NVIDIA GTX 1650 Ti (4 GB VRAM) and 16 GB RAM:

| Metric | Observed result |
|---|---:|
| Local LLM generation throughput | 58.24 tokens/sec |
| RAG retrieval latency | 1.068 s |
| RAG generation latency | 10.162 s |
| End-to-end RAG latency | 11.231 s |
| Unchanged repository synchronization (47 files) | 3.519 s |
| Embeddings generated during unchanged synchronization | 0 |

These are individual development measurements, not production guarantees. Indexing latency excludes embedding model initialization; comparative speedup against full indexing has not yet been measured.

## Testing

```powershell
python -m pytest backend/tests -q
```

**61 reported passing automated tests**, covering indexing, embeddings, RAG, inference failure handling, Merkle trees, and change detection.

Manual synchronization checks passed for unchanged repositories, new files, modified functions, shifted line numbers, and deleted files.

## Current Limitations

- Python-only source parsing and single-repository indexing per database.
- Full file scanning and hashing are still required; recursive Merkle subtree optimization is not implemented.
- Approximate token budgeting and citation identifier validation, not semantic faithfulness verification.
- Stateless chat and limited prompt injection mitigation.
- Raw source code is stored locally in PostgreSQL; production authentication is pending.
- Embedding model changes require rebuilding the index. Formal quality evaluation, load testing, and automated transaction/concurrency tests are pending.

## Roadmap

- [x] Day 1 — Repository scanning and AST indexing
- [x] Day 2 — Embeddings and persistent vector search
- [x] Day 3 — RAG and local LLM integration
- [x] Day 4 — Incremental indexing and Merkle trees
- [ ] Day 5 — FastAPI backend
- [ ] Day 6 — VS Code extension
- [ ] Day 7 — Fill-in-the-middle code completion
- [ ] Day 8 — Agent architecture and tool calling
- [ ] Day 9 — Multi-file editing and approval workflows
- [ ] Day 10 — Redis and caching
- [ ] Day 11 — Asynchronous workers
- [ ] Day 12 — Security and reliability
- [ ] Day 13 — RAG evaluation and benchmarking
- [ ] Day 14 — Documentation and final demo

## Inspiration

Inspired by *System Design for the LLM Era: Patterns and Principles for Production-Grade AI Architecture* by Sampriti Mitra. CodePilot is an independent hands-on implementation of AI-native IDE architecture.

## Author

**Akash Kute** — [Portfolio](https://www.akashkute.com) · [GitHub](https://github.com/akashkuteX) · [LinkedIn](https://www.linkedin.com/in/akash-kute)

---

CodePilot is under active development.
