# CodePilot — AI-Native Coding Assistant

CodePilot is a local-first, repository-aware AI coding assistant that combines semantic code search, Retrieval-Augmented Generation (RAG), incremental indexing, local LLM inference, fill-in-the-middle (FIM) completion, and read-only agentic tool calling to provide context-aware assistance directly from a developer's codebase through a CLI, REST API, and VS Code extension.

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

- Inline Python code completion with ghost text and Tab acceptance.
- Debounced requests, client-side cancellation, stale document checks, and completion concurrency protection.
- Persistent HTTPX connections for low-latency local completion.

- Native Ollama tool calling with Qwen3 1.7B, validated tool registry, bounded agent loop and execution traces.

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

### Inline completion flow

```mermaid
flowchart LR
    A[Python editor] --> B[350 ms debounce]
    B --> C[Prefix and suffix]
    C --> D[POST /complete]
    D --> E[Concurrency guard and FIM prompt]
    E --> F[Persistent HTTPX client]
    F --> G[Ollama Qwen2.5-Coder 0.5B Base]
    G --> H[Cancellation and document version checks]
    H --> I[Ghost text]
```

The extension sends up to 3,000 prefix characters and 1,000 suffix characters. The backend constructs a raw FIM prompt using prefix, suffix and middle tokens. The completion model uses a 2,048-token context window, a 32-token generation budget, temperature 0.1 and a 10-minute keep-alive. A shared HTTPX client reuses connections and disables environment proxy configuration for local Ollama. FastAPI closes the client on shutdown. A nonblocking lock rejects overlapping completion requests with HTTP 429; cancelled or stale suggestions are discarded by the extension.

### Agent execution flow

```mermaid
flowchart TD
    U[POST /agent] --> A[Agent engine]
    A --> M[Qwen3 1.7B via Ollama]
    M --> D{Tool calls?}
    D -->|Yes| R[Validate registered tool arguments]
    R --> T[Execute read-only repository tool]
    T --> H[Append bounded tool result]
    H --> A
    D -->|No| F[Return answer and execution trace]
    A -->|Limit reached| I[Return incomplete status]
```

## Technology Stack

| Component | Technology |
|---|---|
| Language and parsing | Python, AST |
| Embeddings | all-MiniLM-L6-v2 (384 dimensions) |
| Database | PostgreSQL 16, pgvector |
| Vector search | HNSW, cosine similarity |
| Change detection | Merkle trees, SHA-256 |
| RAG inference | Ollama, Qwen2.5-Coder 3B |
| Inline completion | Ollama, Qwen2.5-Coder 0.5B Base, FIM |
| Agent inference | Ollama, Qwen3 1.7B |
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
│   │   ├── completion/   # FIM prompts, models and inference service
│   │   ├── agent/        # Registry, tools, prompts, service and engine
│   │   └── main.py       # FastAPI endpoints and lifespan
│   ├── tests/
│   └── requirements.txt
├── extension/
│   ├── src/
│   │   ├── extension.ts        # Extension activation
│   │   ├── apiClient.ts        # Typed backend HTTP client
│   │   ├── chatViewProvider.ts # Webview and message orchestration
│   │   ├── sourceNavigator.ts  # Validated editor navigation
│   │   ├── inlineCompletionProvider.ts # Inline suggestions
│   │   ├── debounce.ts        # Cancellation-aware delay
│   │   └── types.ts            # API and message contracts
│   ├── media/
│   │   ├── icon.svg
│   │   ├── main.js             # Webview interactions
│   │   └── styles.css
│   ├── package.json
│   └── tsconfig.json
├── agent_demo.py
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
ollama pull qwen2.5-coder:0.5b-base
ollama pull qwen3:1.7b
```

Ensure Ollama is running. The embedding model downloads automatically on first initialization.

The completion model can be configured with `OLLAMA_COMPLETION_MODEL` (default `qwen2.5-coder:0.5b-base`).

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
| POST | `/complete` | Generate inline code from prefix and suffix |
| POST | `/agent` | Execute bounded read-only agent investigation |

Run `/index` before searching or chatting. Example PowerShell request:

```powershell
$body = @{ query = "How does incremental indexing work?"; top_k = 5 } | ConvertTo-Json
Invoke-RestMethod -Uri "http://127.0.0.1:8000/chat" -Method Post -ContentType "application/json" -Body $body
```

Search and chat accept a nonblank query (up to 4,000 characters) and `top_k` from 1 to 20 (default 5). Invalid input returns HTTP 422. Repository changes during indexing can return 409; dependency failures can return 503; unexpected errors can return 500.

The API initializes shared services once per worker using FastAPI lifespan and retrieves them through dependency injection. It uses explicit response schemas to separate internal data models from client contracts. The CLI remains independently usable.

### Code completion API

```powershell
$body = @{ prefix = "def add(a, b):`n    "; suffix = "" } | ConvertTo-Json
Invoke-RestMethod -Uri "http://127.0.0.1:8000/complete" -Method Post -ContentType "application/json" -Body $body | Format-List
```

The response contains `completion`, `total_latency` (seconds), `generation_latency` (seconds), and `generated_tokens`. Prefix is required (maximum 3,000 characters); suffix defaults to an empty string (maximum 1,000 characters). Whitespace is preserved. Invalid input returns 422, busy inference returns 429, unavailable inference returns 503, and unexpected failures return 500. Completion does not require repository indexing.

### Read-only agent API

Set `OLLAMA_AGENT_MODEL=qwen3:1.7b` in `.env` if overriding the default. Index the repository before using semantic search tools.

```powershell
python agent_demo.py
$body = @{ query = "Read backend/app/completion/prompts.py and explain the FIM prompt." } | ConvertTo-Json
Invoke-RestMethod -Uri "http://127.0.0.1:8000/agent" -Method Post -ContentType "application/json" -Body $body | ConvertTo-Json -Depth 20
```

| Tool | Arguments | Purpose |
|---|---|---|
| `search_code` | query, top_k (1–5) | Semantic retrieval |
| `read_file` | file_path | Read allowed Python source |
| `list_files` | none | Discover Python files |
| `find_references` | symbol | Textual symbol matching |

The agent validates arguments using strict Pydantic schemas, checks repository path containment for file reads, and appends tool results to the conversation. Limits: five model iterations, eight tool calls, approximately 2,500 characters per tool result and 7,000 serialized history characters (not exact token limits). The response includes `answer`, `iterations`, `tool_calls`, `total_latency` in seconds and `completed`. Each trace records tool name, arguments, success and latency. `completed` indicates a nonempty final model response, not verified task success. A configured execution limit can return HTTP 200 with `completed=false`. Invalid queries return 422; model service failures can return 503. The agent is currently available via REST and demo script, not the extension UI.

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

### 5. Inline code completion

Open a local Python file in the development host, type a function declaration such as `def is_even(n):`, press Enter and pause. CodePilot can display a ghost-text suggestion; press Tab to accept it. Ensure VS Code inline suggestions are enabled. Disable competing completion extensions when isolating CodePilot behavior.

### Troubleshooting

If the sidebar reports a disconnected backend, verify the API directly:

```powershell
Invoke-RestMethod -Uri "http://127.0.0.1:8000/health" -TimeoutSec 10
```

Wait for backend initialization to finish, then click **Reconnect** or reload the testing window. If a chat answer has missing or invalid citations, the extension displays a warning; use Search to inspect retrieved code directly.

If ghost text is missing, check the FastAPI logs for `/complete` requests. HTTP 429 means another completion is running; HTTP 200 does not guarantee that the editor displays a suggestion. Check cancellation, document changes and inline suggestion settings. Use `ollama ps` to inspect model residency. Cold starts can be slower than warm requests.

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

### Day 7: Completion latency optimization

| Metric | Before | After |
|---|---:|---:|
| Mean backend latency | 2,583.4 ms | 223.2 ms |
| Latency reduction | — | 91.4% |
| Speedup | — | 11.6x |
| Mean backend minus Ollama duration | Not measured directly | 1.92 ms |
| Estimated warm latency including 350 ms debounce | 2,933 ms | 573 ms |

Baseline: five sequential requests, each generating 32 tokens. After optimization: three logged warm requests (177.56, 222.90 and 269.07 ms). The change combined persistent HTTPX client reuse and `trust_env=False`; their individual contributions were not isolated. The model was observed running fully on GPU. Estimated editor latency excludes additional transport and rendering overhead; it is not a measured end-to-end percentile or production SLA. Formal evaluation remains pending.

### Day 8: Agent experiments

| Metric | Initial demo | Revised descriptions and prompt |
|---|---:|---:|
| Total latency | 57.13 s | 9.70 s |
| Iterations | 3 | 2 |
| Successful tool calls | 1/2 | 1/1 |

The revised run selected `read_file` correctly. Observed latency was 83% lower, but these are individual runs; model warm-up and caching may contribute. A subsequent live API request took 15.47 s and successfully read the requested file, yet gave an incorrect FIM example. Tool success does not guarantee answer faithfulness. Qwen3 1.7B reported 1.7 GB and 100% GPU placement in Ollama; simultaneous model residency was not verified.

## Testing

```powershell
python -m pytest backend/tests -q
```

Run the API tests separately:

```powershell
python -m pytest backend/tests/test_api.py -v
```

**Latest reported result: 113 passing backend tests.**

Day 8 adds 30 tests: registry (7), repository tools (10), agent engine (8), and agent API (5).

```powershell
python -m pytest backend/tests/test_tool_registry.py backend/tests/test_repository_tools.py backend/tests/test_agent_engine.py backend/tests/test_agent_api.py -v
```

The live agent API was exercised successfully, but its answer accuracy was imperfect. Manual RAG and completion regression checks after Day 8 integration remain unconfirmed.

Day 7 adds four FIM prompt tests, six completion service tests and six completion API tests. Coverage includes whitespace preservation, context limits, concurrency rejection, timeout handling, lock release and HTTP status mapping. The actual suite contains 83 tests; the earlier planned total of 91 was not verified.

```powershell
python -m pytest backend/tests/test_completion_prompts.py backend/tests/test_completion_service.py backend/tests/test_completion_api.py -v
```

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

Day 7 manual integration checks passed: ghost text appears, Tab accepts suggestions, rapid typing does not insert outdated suggestions, suggestions appear across different functions, and RAG chat still works.

The extension checks are manual, not part of the 113 passing backend tests. Automated extension tests and a complete negative-path security test suite are pending.

## Current Limitations

- Python-only source parsing and single-repository indexing per database.
- Full file scanning and hashing are still required; recursive Merkle subtree optimization is not implemented.
- Approximate token budgeting and citation identifier validation, not semantic faithfulness verification.
- Stateless chat and limited prompt injection mitigation.
- Raw source code is stored locally in PostgreSQL; production authentication is pending.
- Embedding model changes require rebuilding the index. Formal quality evaluation, load testing, and automated transaction/concurrency tests are pending.
- Localhost-only API with synchronous endpoints and a single worker in the documented launch configuration; no authentication, rate limiting, streaming, or background indexing.
- Health checks do not verify dependency readiness. Completion requests have a per-process concurrency guard; shared protection across chat and completion, and more granular service exceptions, remain pending.
- Extension navigation requires a single local workspace matching the backend's configured repository; arbitrary workspace indexing is not implemented.
- Chat citations can be missing or invalid, and retrieved chunks passing a similarity threshold are not necessarily relevant.
- Observed extension chat backend latency of 45–56 seconds requires investigation.
- No persistent extension chat history, Marketplace release, agent UI integration, or automated code editing yet.

- Inline completion is Python-only; the 32-token budget can truncate suggestions, and generated code is not syntax-validated.
- Client cancellation does not propagate reliably to synchronous backend inference; overlapping requests can still return 429. No completion retry or response cache is implemented.
- Warm latency results use small samples; cold starts, larger prompts and competing model workloads may increase latency.

- Agent tool selection and answer faithfulness are imperfect; reference search is textual, not semantic dependency analysis.
- Repository scanning can be slow; path checks are not a full sandbox and source files may contain secrets. Semantic retrieval can return stale indexed content.
- Agent context limits are character-based, duplicate calls are not prevented, malformed tool responses are not comprehensively handled, and no global deadline or agent concurrency guard exists.
- No automatic file writes or terminal execution are exposed to the agent.

## Roadmap

- [x] Day 1 — Repository scanning and AST indexing
- [x] Day 2 — Embeddings and persistent vector search
- [x] Day 3 — RAG and local LLM integration
- [x] Day 4 — Incremental indexing and Merkle trees
- [x] Day 5 — FastAPI backend
- [x] Day 6 — VS Code extension
- [x] Day 7 — Fill-in-the-middle code completion
- [x] Day 8 — Agent architecture and tool calling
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
