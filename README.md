# CodePilot — AI-Native Coding Assistant

CodePilot is a local-first, repository-aware AI coding assistant that combines semantic code search, Retrieval-Augmented Generation (RAG), incremental indexing, and local LLM inference to provide context-aware assistance directly from a developer's codebase through a CLI, REST API, and VS Code extension.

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
- Interactive CLI and FastAPI REST endpoints for indexing, search, and chat.
- Pydantic contracts, lifespan-managed services, dependency injection, and Swagger UI.
- VS Code sidebar with backend connectivity checks, repository synchronization, semantic search, and RAG chat.
- Typed extension HTTP client with request timeouts and error handling.
- Webview messaging with nonce-based Content Security Policy and text-only rendering of returned content.
- Clickable search results and valid chat citations with editor line selection.
- Workspace path containment and symbolic-link validation for source navigation.
- Automated backend regression and mocked HTTP API tests, plus manual extension integration checks.

## Architecture

```mermaid
flowchart TD
    UI[VS Code Webview] <-->|Messages| HOST[TypeScript Extension Host]
    HOST <-->|Local HTTP| API[FastAPI REST API]
    HOST --> NAV[Validated Source Navigator]
    NAV --> EDITOR[VS Code Editor]
    CLI[CLI] --> A[Source Repository]
    API --> A
    CLI --> F[User Query]
    API --> F
    A --> B[Merkle Snapshot and Change Detection]
    B --> C[AST Chunking and Content Hash Comparison]
    C --> D[Selective Embedding Generation]
    D --> E[(PostgreSQL + pgvector)]
    C -->|Metadata and stale chunks| E
    F --> G[Query Embedding]
    G --> H[Semantic Retrieval]
    E --> H
    H --> S[Search Results]
    H --> I[Context and Prompt Builder]
    I --> J[Ollama - Qwen2.5-Coder]
    J --> K[Citation Validator]
    K --> L[Answer + Sources + Metrics]
```

Incremental indexing compares repository fingerprints, processes affected files, and regenerates embeddings only for new or modified chunks. Vector changes and snapshots are committed in a shared database transaction. Unchanged repositories skip chunk processing and embedding generation.

The VS Code webview sends messages to the extension host, which calls the local FastAPI backend. Search returns retrieved chunks without LLM generation; chat builds context and generates an answer. Source navigation runs locally in the extension host without a backend request.

## Technology Stack

| Component | Technology |
|---|---|
| Language and parsing | Python, AST |
| Embeddings | all-MiniLM-L6-v2 (384 dimensions) |
| Database | PostgreSQL 16, pgvector |
| Vector search | HNSW, cosine similarity |
| Change detection | Merkle trees, SHA-256 |
| Local inference | Ollama, Qwen2.5-Coder 3B |
| REST API | FastAPI, Uvicorn, Pydantic |
| API documentation | OpenAPI, Swagger UI |
| Backend HTTP client | HTTPX |
| VS Code extension | TypeScript, VS Code Extension API |
| Webview | HTML, CSS, JavaScript |
| Extension HTTP client | Node.js fetch, AbortController |
| Infrastructure | Docker Compose |
| Testing | Pytest, unittest.mock, FastAPI TestClient, manual extension checks |

## Project Structure

```text
CodePilot/
├── backend/
│   ├── app/
│   │   ├── api/          # Request schemas and dependency injection
│   │   ├── indexing/     # AST parsing, snapshots, incremental indexing
│   │   ├── embeddings/   # Embedding generation and similarity
│   │   ├── retrieval/    # Semantic search
│   │   ├── storage/      # Vector storage, snapshots and SQL schema
│   │   ├── llm/          # Local model inference
│   │   ├── rag/          # Context, prompts, orchestration and citations
│   │   └── main.py       # FastAPI endpoints and lifespan
│   ├── tests/
│   └── requirements.txt
├── extension/
│   ├── src/
│   │   ├── extension.ts        # Extension activation
│   │   ├── apiClient.ts        # Typed backend HTTP client
│   │   ├── chatViewProvider.ts # Webview and message orchestration
│   │   ├── sourceNavigator.ts  # Validated editor navigation
│   │   └── types.ts            # API and message contracts
│   ├── media/
│   │   ├── icon.svg
│   │   ├── main.js             # Webview interactions
│   │   └── styles.css
│   ├── package.json
│   └── tsconfig.json
├── cli.py
├── docker-compose.yml
├── .env.example
└── README.md
```

## Getting Started

**Prerequisites:** Python 3.10+, Git, Docker Desktop, and Ollama. For extension development, install Node.js 22 (recommended), npm, and VS Code 1.90 or later. A GPU is optional but recommended.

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

## REST API Usage

With PostgreSQL and Ollama running, start the API from the repository root:

```powershell
python -m uvicorn backend.app.main:app --host 127.0.0.1 --port 8000
```

Open [Swagger UI](http://127.0.0.1:8000/docs) to execute requests interactively.

| Method | Endpoint | Description |
|---|---|---|
| GET | `/health` | Application liveness |
| POST | `/index` | Synchronize the configured repository (no body) |
| POST | `/search` | Retrieve relevant code chunks and similarity scores |
| POST | `/chat` | Generate an answer with sources, citations, and latency metrics |

Run `/index` before searching or chatting. Example PowerShell request:

```powershell
$body = @{ query = "How does incremental indexing work?"; top_k = 5 } | ConvertTo-Json
Invoke-RestMethod -Uri "http://127.0.0.1:8000/chat" -Method Post -ContentType "application/json" -Body $body
```

Search and chat accept a nonblank query (up to 4,000 characters) and `top_k` from 1 to 20 (default 5). Invalid input returns HTTP 422. Repository changes during indexing can return 409; dependency failures can return 503; unexpected errors can return 500.

The API initializes shared services once per worker using FastAPI lifespan and retrieves them through dependency injection. It uses explicit response schemas to separate internal data models from client contracts. The CLI remains independently usable.

## VS Code Extension Usage

The extension currently runs in an Extension Development Host; it is not published to the Marketplace.

### 1. Build the extension

Keep the backend running in a separate terminal. From the repository root:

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

If VS Code redirects to the original development window or opens without a folder, use **Workspaces: Add Folder to Workspace** in the testing window and add the CodePilot repository. Save the workspace outside the repository using **File > Save Workspace As**. For example, with a checkout at `D:\CodePilot` and a saved workspace at `D:\CodePilot-Test.code-workspace`:

```powershell
code --new-window --extensionDevelopmentPath="D:\CodePilot\extension" "D:\CodePilot-Test.code-workspace"
```

The saved workspace must contain exactly one local folder pointing to the indexed repository. The development and testing windows share the same files on disk. After TypeScript changes, compile again and use **Developer: Reload Window** in the testing host.

### 3. Use CodePilot

Open the CodePilot activity bar icon. Check that the status reads **Backend connected**.

| Control | Behavior |
|---|---|
| Reconnect | Check the local backend health endpoint |
| Index Repository | Synchronize the configured repository and display statistics |
| Search | Retrieve code chunks, similarity scores, and clickable source paths |
| Send | Generate a repository-aware answer, valid citations when available, and latency metrics |
| Enter | Submit a chat query |
| Shift+Enter | Insert a newline |

Example queries:

- How are embeddings generated?
- How does incremental indexing work?
- How does the RAG engine validate citations?

### 4. Source navigation

Click a file path in a search result or a valid citation in a chat response to open the file and select its source lines. The extension converts one-based AST line numbers into zero-based VS Code positions.

The navigator rejects absolute paths, paths escaping the workspace, symbolic links resolving outside it, and invalid line ranges. Outdated line ranges may require reindexing. Navigation is independent of backend requests and can be used while another chat request is running.

These checks mitigate ordinary path traversal; they are not a complete filesystem sandbox. The workspace must match the repository indexed by the backend. The current backend indexes its own configured repository, not whichever file is active in VS Code.

### Troubleshooting

If the sidebar reports a disconnected backend, verify the API directly:

```powershell
Invoke-RestMethod -Uri "http://127.0.0.1:8000/health" -TimeoutSec 10
```

Wait for backend initialization to finish, then click **Reconnect** or reload the testing window. If a chat answer has missing or invalid citations, the extension displays a warning; use Search to inspect retrieved code directly.

## Performance

Preliminary measurements on Windows 11 with an NVIDIA GTX 1650 Ti (4 GB VRAM) and 16 GB RAM:

| Metric | Observed result |
|---|---:|
| Local LLM generation throughput | 58.24 tokens/sec |
| RAG retrieval latency | 1.068 s |
| RAG generation latency | 10.162 s |
| End-to-end CLI RAG latency | 11.231 s |
| Unchanged repository synchronization (47 files) | 3.519 s |
| Embeddings generated during unchanged synchronization | 0 |
| VS Code chat: embeddings query (reported backend latency) | 56.07 s |
| VS Code chat: incremental indexing query (reported backend latency) | 45.17 s |

These are individual development measurements, not production guarantees. Indexing latency excludes embedding model initialization; comparative speedup against full indexing has not yet been measured. The CLI and extension observations use different requests or runtime conditions and do not isolate extension overhead. Formal benchmarking is pending.

## Testing

```powershell
python -m pytest backend/tests -q
```

Run the API tests separately:

```powershell
python -m pytest backend/tests/test_api.py -v
```

| Test area | Expected count |
|---|---:|
| Indexing and chunking | 13 |
| Embeddings and similarity | 11 |
| RAG pipeline | 26 |
| Incremental indexing | 11 |
| REST API | 14 |
| Total | 75 |

API tests mock services to verify validation, serialization, dependency invocation, and error handling without database or LLM calls. They do not exercise the actual lifespan startup or live dependencies. Verify the final passing count with pytest.

Manual synchronization checks passed for unchanged repositories, new files, modified functions, shifted line numbers, and deleted files.

### Extension integration checks

The development session verified backend connectivity, semantic search, chat generation, latency rendering, and clickable search source navigation. Use the following checklist when testing a new build:

- [ ] Backend connection and reconnection
- [ ] Repository indexing statistics
- [ ] Semantic search results and similarity scores
- [ ] Search source navigation and correct line selection
- [ ] RAG chat response and latency metrics
- [ ] Valid chat citation navigation when citations are available
- [ ] Missing or invalid citation warning
- [ ] Loading state and keyboard behavior
- [ ] Rejection of invalid paths and line ranges

The extension checks are manual, not part of the 75 expected backend tests. Automated extension tests and a complete negative-path security test suite are pending.

## Current Limitations

- Python-only source parsing and single-repository indexing per database.
- Full file scanning and hashing are still required; recursive Merkle subtree optimization is not implemented.
- Approximate token budgeting and citation identifier validation, not semantic faithfulness verification.
- Stateless chat and limited prompt injection mitigation.
- Raw source code is stored locally in PostgreSQL; production authentication is pending.
- Embedding model changes require rebuilding the index. Formal quality evaluation, load testing, and automated transaction/concurrency tests are pending.
- Localhost-only API with synchronous endpoints and a single worker in the documented launch configuration; no authentication, rate limiting, streaming, or background indexing.
- Health checks do not verify dependency readiness. Concurrent inference protection and granular service exceptions remain pending.
- Extension navigation requires a single local workspace matching the backend's configured repository; arbitrary workspace indexing is not implemented.
- Chat citations can be missing or invalid, and retrieved chunks passing a similarity threshold are not necessarily relevant.
- Observed extension chat backend latency of 45–56 seconds requires investigation.
- No persistent extension chat history, Marketplace release, inline completion, agentic tool execution, or automated code editing yet.

## Roadmap

- [x] Day 1 — Repository scanning and AST indexing
- [x] Day 2 — Embeddings and persistent vector search
- [x] Day 3 — RAG and local LLM integration
- [x] Day 4 — Incremental indexing and Merkle trees
- [x] Day 5 — FastAPI backend
- [x] Day 6 — VS Code extension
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
