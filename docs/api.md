# REST API Reference

## Overview

CodePilot exposes a FastAPI REST interface for repository indexing, retrieval, chat, inline completion, and read-only agent execution.

Default base URL:

```text
http://127.0.0.1:8000
```

Interactive documentation:

- Swagger UI: http://127.0.0.1:8000/docs
- OpenAPI schema: http://127.0.0.1:8000/openapi.json

The running OpenAPI schema is the authoritative reference for exact request and response contracts.

## Authentication

Protected endpoints require the `X-API-Key` header.

Prepare authentication headers in PowerShell from the repository root:

```powershell
$baseUrl = "http://127.0.0.1:8000"

$apiKey = python -c "from dotenv import load_dotenv; import os; load_dotenv('.env'); print(os.getenv('CODEPILOT_API_KEY'))"

$headers = @{
    "X-API-Key" = $apiKey
}
```

The following examples assume these variables have been initialized.

## Endpoint Summary

| Method | Endpoint | Purpose | Rate Limit |
|---|---|---|---:|
| GET | `/health` | Application liveness | — |
| GET | `/ready` | Dependency readiness | — |
| POST | `/index` | Synchronous indexing | 2/min |
| POST | `/index/async` | Background indexing | 5/min |
| GET | `/jobs/{job_id}` | Job status and result | 120/min |
| POST | `/search` | Code retrieval | 30/min |
| POST | `/chat` | Repository-aware generation | 10/min |
| POST | `/complete` | Inline completion | 60/min |
| POST | `/agent` | Read-only agent execution | 5/min |

## Health and Readiness

### GET /health

Returns application liveness.

```powershell
Invoke-RestMethod "$baseUrl/health"
```

### GET /ready

Checks connectivity to PostgreSQL, cache Redis, queue Redis, and Ollama.

```powershell
Invoke-RestMethod "$baseUrl/ready"
```

Returns