# Installation and Configuration

## Prerequisites

| Dependency | Requirement |
|---|---|
| Python | 3.10+ |
| Git | Repository management |
| Docker | Docker Compose support |
| Ollama | Local model inference |
| Node.js | Version 22 recommended |
| VS Code | Version 1.90+ |

Node.js and VS Code are required only for extension development.

A GPU is optional but recommended for local inference.

The project has been developed and tested primarily on Windows. The following commands use PowerShell.

## 1. Clone the Repository

```powershell
git clone https://github.com/akashkuteX/CodePilot.git
cd CodePilot
```

## 2. Configure the Python Environment

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1

python -m pip install --upgrade pip
pip install -r backend/requirements.txt
```

For development and testing:

```powershell
pip install -r backend/requirements-dev.txt
```

## 3. Configure Environment Variables

```powershell
Copy-Item .env.example .env
```

Generate an API key:

```powershell
python -c "import secrets; print(secrets.token_urlsafe(32))"
```

Set the generated value as `CODEPILOT_API_KEY` in `.env`.

Configure `POSTGRES_PASSWORD` with a local database password.

Never commit `.env` or actual credentials.

### Database Configuration

| Parameter | Default |
|---|---|
| Host | 127.0.0.1 |
| Port | 5433 |
| Database | codepilot |
| User | codepilot |

Use a dedicated database for a single indexed repository.

Do not reuse an existing database containing another project's code index.

### Retrieval Configuration

```dotenv
SEARCH_MODE=hybrid
```

Supported modes:

| Mode | Description |
|---|---|
| semantic | Cosine similarity retrieval |
| hybrid | Semantic and lexical retrieval combined through RRF |

The search engine falls back to semantic mode when the setting is absent.

### Cache Configuration

```dotenv
REDIS_HOST=127.0.0.1
REDIS_PORT=6379
REDIS_DB=0
CACHE_ENABLED=true
```

Setting `CACHE_ENABLED=false` disables application caching but does not disable Redis-backed rate limiting.

### Background Queue Configuration

```dotenv
QUEUE_REDIS_HOST=127.0.0.1
QUEUE_REDIS_PORT=6380
QUEUE_REDIS_DB=0

INDEX_QUEUE_NAME=indexing
INDEX_JOB_TIMEOUT=600
INDEX_JOB_RESULT_TTL=3600
INDEX_JOB_MAX_RETRIES=2
```

### Model Configuration

The default Ollama endpoint is:

`http://localhost:11434`

The default workload models are:

| Workload | Model |
|---|---|
| Repository chat | qwen2.5-coder:3b |
| Inline completion | qwen2.5-coder:0.5b-base |
| Agent execution | qwen3:1.7b |
| Embeddings | all-MiniLM-L6-v2 |

Optional model overrides:

```dotenv
OLLAMA_COMPLETION_MODEL=qwen2.5-coder:0.5b-base
OLLAMA_AGENT_MODEL=qwen3:1.7b
```

Refer to `.env.example` for the current supported configuration.

## 4. Start Infrastructure

```powershell
docker compose up -d
docker compose ps
```

Expected infrastructure:

| Container | Host Port |
|---|---:|
| codepilot-postgres | 5433 |
| codepilot-redis | 6379 |
| codepilot-redis-queue | 6380 |

Verify PostgreSQL:

```powershell
docker exec codepilot-postgres pg_isready -U codepilot -d codepilot
```

Verify Redis:

```powershell
docker exec codepilot-redis redis-cli ping
docker exec codepilot-redis-queue redis-cli ping
```

Both Redis instances should return `PONG`.

## 5. Initialize the Database

```powershell
Get-Content backend/app/storage/schema.sql -Raw |
    docker exec -i codepilot-postgres psql -v ON_ERROR_STOP=1 -U codepilot -d codepilot
```

The schema initializes the required code storage, vector search, lexical retrieval, and repository snapshot structures.

Verify database extensions:

```powershell
docker exec codepilot-postgres psql -U codepilot -d codepilot -c "SELECT extname FROM pg_extension;"
```

The installed extensions should include `vector`.

Inspect database indexes:

```powershell
docker exec codepilot-postgres psql -U codepilot -d codepilot -c "SELECT indexname, indexdef FROM pg_indexes WHERE tablename = 'code_chunks';"
```

## 6. Download Local Models

```powershell
ollama pull qwen2.5-coder:3b
ollama pull qwen2.5-coder:0.5b-base
ollama pull qwen3:1.7b
```

Verify available models:

```powershell
ollama list
```

Ensure the Ollama service is running.

The Sentence Transformer embedding model downloads automatically during its first initialization.

Initial model downloads require an internet connection. Subsequent inference can run locally.

## 7. Index the Repository

```powershell
python cli.py index --path .
```

Verify stored chunks:

```powershell
python cli.py count
```

Test retrieval:

```powershell
python cli.py search --query "How are embeddings generated?" --top-k 5
```

Test repository-aware generation:

```powershell
python cli.py chat --query "How does incremental indexing work?" --metrics
```

Repeated indexing synchronizes changes instead of regenerating every embedding.

## 8. Start the Backend

```powershell
python -m uvicorn backend.app.main:app --host 127.0.0.1 --port 8000
```

Verify liveness and readiness:

```powershell
Invoke-RestMethod http://127.0.0.1:8000/health
Invoke-RestMethod http://127.0.0.1:8000/ready
```

API documentation:

- Swagger UI: http://127.0.0.1:8000/docs
- OpenAPI: http://127.0.0.1:8000/openapi.json

See [API Reference](api.md) for authenticated request examples.

## 9. Start the Background Worker

Open another terminal from the repository root:

```powershell
.\.venv\Scripts\Activate.ps1
python -m backend.app.jobs.worker
```

The worker must remain running to process asynchronous indexing jobs.

Synchronous indexing and CLI operations do not require the worker.

## 10. Build the VS Code Extension

Keep the backend running.

```powershell
cd extension
npm ci
npm run compile
cd ..
```

Launch an Extension Development Host:

```powershell
$repo = (Get-Location).Path

code --new-window --extensionDevelopmentPath="$repo\extension" "$repo"
```

Configure the extension with the same API key used by the backend.

Open the CodePilot activity bar and verify connectivity.

The development workspace must contain the repository indexed by the backend.

See [VS Code Integration](extension.md) for usage and implementation details.

## Running Tests

```powershell
python -m pytest backend/tests/ -q
```

Compile the extension:

```powershell
cd extension
npm run compile
cd ..
```

## Troubleshooting

### Backend Disconnected

Check whether the backend is running:

```powershell
Invoke-RestMethod http://127.0.0.1:8000/health
```

Verify the extension API key, backend URL, and application logs.

### HTTP 401

The API key is missing or incorrect.

Ensure the backend and client use the same configured key.

### HTTP 429

The request exceeded an endpoint rate limit or the completion service is busy.

Respect the Retry-After header when present.

### HTTP 503

Inspect dependency readiness:

```powershell
Invoke-RestMethod http://127.0.0.1:8000/ready
```

Verify PostgreSQL, Redis, and Ollama independently.

### PostgreSQL Unavailable

```powershell
docker compose ps
docker start codepilot-postgres
docker exec codepilot-postgres pg_isready -U codepilot -d codepilot
```

### Redis Unavailable

```powershell
docker start codepilot-redis
docker start codepilot-redis-queue
```

Verify both Redis instances using `redis-cli ping`.

### Background Jobs Remain Queued

Confirm the RQ worker is running.

Ensure the API and worker use identical queue connection settings and queue names.

Inspect the worker terminal for execution errors.

### Inspect Failed Jobs

```powershell
docker exec codepilot-redis-queue redis-cli ZRANGE rq:failed:indexing 0 -1
```

Failed jobs that exhausted their retries are not automatically restarted after dependency recovery.

### Missing Search Results

Verify that the repository has been indexed.

Check the configured retrieval mode and database contents.

Ensure the query concerns supported source files.

### Missing or Invalid Citations

Inspect retrieved code through the search interface.

Citation identifier validation does not guarantee factual correctness.

### Inline Completion Not Appearing

Check:

- VS Code inline suggestions are enabled.
- The active document is a Python file.
- The backend receives completion requests.
- The completion model is installed.
- Another extension is not interfering with suggestions.

Inspect loaded models:

```powershell
ollama ps
```

Cold model initialization may substantially increase latency.

## Shutdown

Stop the backend and worker using Ctrl+C.

Stop infrastructure:

```powershell
docker compose down
```

Database and queue volumes are retained.

Avoid using `docker compose down -v` unless you intentionally want to remove persistent data.