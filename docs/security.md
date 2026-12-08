# Security Model

## Overview

CodePilot is designed for trusted local development environments.

Its security controls reduce accidental credential exposure, unauthorized API access, unsafe repository access, and uncontrolled model-driven execution.

The system is not designed as an unrestricted public or multi-tenant AI service.

## Security Boundaries

```mermaid
flowchart TD
    C[Client] --> AUTH[API Key Authentication]
    AUTH --> RATE[Rate Limiting]
    RATE --> API[Application Services]

    FS[Repository Files] --> FILTER[Sensitive File Filtering]
    FILTER --> REDACT[Secret Redaction]
    REDACT --> INDEX[Indexed Source and Embeddings]

    INDEX --> CONTEXT[Untrusted Retrieved Context]
    CONTEXT --> LLM[Local LLM]

    LLM --> TOOLS[Validated Read-only Tools]
    TOOLS --> PATH[Repository Path Validation]

    HUMAN[Human Approval] --> EDIT[Controlled Editing Executor]
    EDIT --> HASH[Original Content Validation]
    HASH --> WRITE[File Replacement]
```

The editing subsystem remains independent of the read-only agent.

## API Authentication

Protected API endpoints require an API key supplied through the following header:

```http
X-API-Key: <configured-api-key>
```

The backend reads the expected key from `CODEPILOT_API_KEY`.

Keys must satisfy the configured minimum length requirement.

Authentication uses constant-time comparison to reduce timing-based information leakage.

Missing or invalid credentials are rejected with HTTP 401.

Health and readiness endpoints are intentionally accessible without authentication for trusted local monitoring.

### Credential Management

Generate a local API key:

```powershell
python -c "import secrets; print(secrets.token_urlsafe(32))"
```

Store the generated value in `.env`.

The VS Code extension stores API credentials using SecretStorage.

Never commit real credentials or `.env` files to version control.

## Rate Limiting

CodePilot uses Redis-backed fixed-window rate limiting.

An atomic Lua operation increments request counters and initializes their expiration.

| Endpoint | Requests per Minute |
|---|---:|
| `/chat` | 10 |
| `/agent` | 5 |
| `/complete` | 60 |
| `/search` | 30 |
| `/index` | 2 |
| `/index/async` | 5 |
| `/jobs/{job_id}` | 120 |

Requests exceeding the configured limit receive HTTP 429 with a Retry-After header.

Rate-limit responses include limit and remaining-request metadata.

If the rate limiter is unavailable, protected requests fail with HTTP 503 rather than bypassing enforcement.

The current implementation uses a shared authenticated identity rather than independent per-user quotas.

Rate-limit counters share the cache Redis eviction policy and can be affected by memory pressure.

## Sensitive File Exclusion

Repository scanning excludes known sensitive files, directories, and credential-related extensions.

Examples include:

- Environment files.
- SSH and cloud credential directories.
- Private key files.
- Credential and secret configuration files.
- Virtual environments and dependency directories.
- Git metadata.

The scanner excludes symbolic-link files and limits indexing to supported Python source files.

Exclusion policies reduce exposure but cannot identify every sensitive file naming convention.

## Secret Redaction

CodePilot