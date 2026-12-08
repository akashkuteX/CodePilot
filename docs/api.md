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

Returns HTTP 200 when dependencies are ready and HTTP 503 otherwise.

Readiness does not guarantee model quality or background worker availability.

## Repository Indexing

### POST /index

Synchronizes the configured repository with the persistent code index.

```powershell
$body = @{
    repo_path = (Get-Location).Path
} | ConvertTo-Json

Invoke-RestMethod `
    -Uri "$baseUrl/index" `
    -Method Post `
    -Headers $headers `
    -ContentType "application/json" `
    -Body $body
```

The request waits until indexing completes.

Indexing results include:

| Field | Description |
|---|---|
| `added_files` | Newly discovered files |
| `modified_files` | Changed files |
| `deleted_files` | Removed files |
| `unchanged_files` | Unchanged files |
| `generated_embeddings` | Newly generated vectors |
| `reused_embeddings` | Reused existing vectors |
| `deleted_chunks` | Removed stale chunks |
| `updated_metadata` | Metadata-only changes |
| `total_latency` | Indexing pipeline duration in seconds |

Repeated synchronization avoids regenerating unchanged embeddings.

Repository changes detected during indexing can return HTTP 409.

## Background Indexing

### POST /index/async

Submits an indexing job without waiting for execution to finish.

```powershell
$body = @{
    repo_path = (Get-Location).Path
} | ConvertTo-Json

$job = Invoke-RestMethod `
    -Uri "$baseUrl/index/async" `
    -Method Post `
    -Headers $headers `
    -ContentType "application/json" `
    -Body $body

$job
```

Example response:

```json
{
  "job_id": "4ae1d679-1ae6-454a-a854-b74aeb3fe6af",
  "status": "queued"
}
```

Returns HTTP 202 Accepted.

Acceptance confirms job submission, not successful indexing.

An RQ worker must be running to process queued jobs.

### GET /jobs/{job_id}

Retrieves job status and available results.

```powershell
Invoke-RestMethod `
    -Uri "$baseUrl/jobs/$($job.job_id)" `
    -Headers $headers |
    ConvertTo-Json -Depth 10
```

Response fields include:

| Field | Description |
|---|---|
| `job_id` | Job identifier |
| `status` | Current execution state |
| `created_at` | Submission timestamp |
| `started_at` | Recorded execution start |
| `ended_at` | Recorded execution end |
| `retries_left` | Remaining retries |
| `result` | Completed indexing result, when available |
| `error` | Sanitized failure message, when applicable |

A successful job may retain unused retries.

Unknown or expired jobs return HTTP 404.

### Job Polling

```powershell
for ($i = 0; $i -lt 120; $i++) {
    $status = Invoke-RestMethod `
        -Uri "$baseUrl/jobs/$($job.job_id)" `
        -Headers $headers

    Write-Host "Status: $($status.status)"

    if ($status.status -in @(
        "completed",
        "failed",
        "stopped",
        "canceled"
    )) {
        $status | ConvertTo-Json -Depth 10
        break
    }

    Start-Sleep -Seconds 1
}
```

Polling termination does not cancel an active job.

## Code Search

### POST /search

Retrieves ranked source chunks without invoking the generation model.

Request parameters:

| Field | Type | Constraint |
|---|---|---|
| `query` | string | Nonblank, maximum 4,000 characters |
| `top_k` | integer | 1–20, default 5 |

Example:

```powershell
$body = @{
    query = "How are embeddings generated?"
    top_k = 5
} | ConvertTo-Json

Invoke-RestMethod `
    -Uri "$baseUrl/search" `
    -Method Post `
    -Headers $headers `
    -ContentType "application/json" `
    -Body $body |
    ConvertTo-Json -Depth 10
```

Search results include source paths, symbol names, line ranges, code content, and ranking scores.

The retrieval strategy is configured through `SEARCH_MODE`.

Score interpretation depends on the configured mode:

- Semantic mode: cosine similarity.
- Hybrid mode: Reciprocal Rank Fusion score.

These scores are not directly comparable.

## Repository-Aware Chat

### POST /chat

Retrieves repository context and generates a source-aware answer.

Request parameters are identical to the search endpoint.

```powershell
$body = @{
    query = "How does incremental indexing work?"
    top_k = 5
} | ConvertTo-Json

Invoke-RestMethod `
    -Uri "$baseUrl/chat" `
    -Method Post `
    -Headers $headers `
    -ContentType "application/json" `
    -Body $body |
    ConvertTo-Json -Depth 10
```

Response components include:

| Field | Description |
|---|---|
| `answer` | Generated response |
| `sources` | Retrieved source metadata |
| `citations` | Citation validation information |
| `metrics` | Pipeline latency and context statistics |

Citation validation checks source identifiers rather than factual correctness.

Run repository indexing before using search or chat.

## Inline Completion

### POST /complete

Generates code between the supplied prefix and suffix.

| Field | Type | Constraint |
|---|---|---|
| `prefix` | string | Required, maximum 3,000 characters |
| `suffix` | string | Maximum 1,000 characters, default empty |

Whitespace is preserved.

```powershell
$body = @{
    prefix = "def is_even(number):`n    return "
    suffix = ""
} | ConvertTo-Json

Invoke-RestMethod `
    -Uri "$baseUrl/complete" `
    -Method Post `
    -Headers $headers `
    -ContentType "application/json" `
    -Body $body
```

Response fields:

| Field | Description |
|---|---|
| `completion` | Generated code |
| `total_latency` | Backend execution time in seconds |
| `generation_latency` | Generation time in seconds |
| `generated_tokens` | Number of generated tokens |

Completion does not require repository indexing.

Concurrent completion requests can return HTTP 429 when the service is busy.

## Agent Execution

### POST /agent

Runs a bounded, read-only repository investigation.

The query must be nonblank and contain no more than 2,000 characters.

```powershell
$body = @{
    query = "Inspect the completion prompt implementation and explain how FIM works."
} | ConvertTo-Json

Invoke-RestMethod `
    -Uri "$baseUrl/agent" `
    -Method Post `
    -Headers $headers `
    -ContentType "application/json" `
    -Body $body |
    ConvertTo-Json -Depth 20
```

Response fields:

| Field | Description |
|---|---|
| `answer` | Final model response |
| `iterations` | Number of model iterations |
| `tool_calls` | Tool execution traces |
| `total_latency` | Total execution time in seconds |
| `completed` | Whether a final response was produced |

Execution limits can result in HTTP 200 with `completed=false`.

A completed response does not establish factual correctness or verified task success.

The agent cannot automatically modify repository files.

## HTTP Status Codes

| Status | Meaning |
|---|---|
| 200 | Successful request |
| 202 | Background job accepted |
| 401 | Missing or invalid API credentials |
| 404 | Unknown or expired job |
| 409 | Repository state conflict |
| 422 | Invalid request data |
| 429 | Rate limit exceeded or completion service busy |
| 500 | Unexpected internal error |
| 503 | Required dependency unavailable |

Not every status code applies to every endpoint.

## Rate Limit Headers

Rate-limit enforcement provides request quota metadata through response headers, including:

- `X-RateLimit-Limit`
- `X-RateLimit-Remaining`
- `X-RateLimit-Reset-After`

Rate-limited responses include `Retry-After`.

## Service Lifecycle

FastAPI initializes shared application services through its lifespan handler.

Dependencies are reused within the API process and released during shutdown where applicable.

Pydantic request and response models define the public API contracts.

## Current API Limitations

- Shared API key authentication.
- Shared authenticated rate-limit identity.
- No public editing endpoints.
- No streaming generation endpoint.
- No background job cancellation endpoint.
- Single-repository deployment assumptions.
- Local infrastructure configuration.

See [Security](security.md) and [Infrastructure](infrastructure.md) for operational boundaries.