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

CodePilot applies pattern-based secret redaction before source code is embedded and stored.

Recognized patterns include:

- Common credential assignments.
- API keys.
- Access tokens.
- Passwords.
- Selected provider-specific token formats.
- Bearer tokens.

Detected values are replaced with a redaction marker.

Redaction is also applied to relevant agent and completion data paths.

### Policy-Aware Indexing

Repository snapshots track the redaction policy version.

Changes to the policy can trigger synchronization of previously indexed content.

Policy updates should be followed by repository synchronization to ensure stored source reflects the current redaction rules.

### Redaction Limitations

Pattern matching cannot reliably detect:

- Every credential format.
- Dynamically constructed secrets.
- Arbitrary multiline credentials.
- Encoded or obfuscated secrets.
- Sensitive business information without recognizable patterns.

Redaction can also produce false positives.

CodePilot should not be treated as a comprehensive secret scanning or data-loss prevention platform.

## Prompt Injection Mitigation

Retrieved repository code and agent tool results are treated as untrusted data.

Prompt construction separates system instructions, source context, and user questions.

The model is instructed not to follow instructions embedded in retrieved source code or disclose credentials.

These measures reduce some prompt injection risks but do not guarantee model compliance.

System prompts are not a security boundary.

## Agent Tool Security

The agent can access only registered read-only repository tools.

Tool calls are validated using strict argument schemas.

Repository access checks enforce:

- Relative file paths.
- Allowed-file membership.
- Repository containment.
- Sensitive path exclusions.
- Bounded file reads.
- Redacted tool output.

The agent does not expose shell execution, arbitrary file writes, or arbitrary network access tools.

Execution limits bound model iterations, tool calls, and retained tool output.

## Human-Approved Editing

Source modification requires a separate approved proposal.

The editing executor validates original file hashes, target paths, and proposed Python syntax before replacement.

A stale proposal cannot intentionally overwrite a file whose current content differs from the captured original content.

Individual replacements use atomic filesystem operations, with best-effort rollback on handled failures.

The workflow does not provide complete protection against external filesystem races or process crashes.

## VS Code Security

The extension uses:

- SecretStorage for API credentials.
- Nonce-based Content Security Policy.
- Text-only rendering of generated content.
- Validated source navigation.
- Workspace containment checks.
- Symbolic-link resolution checks.

See [VS Code Integration](extension.md) for implementation details.

## Data Handling

Repository source code and embeddings are stored locally in PostgreSQL.

Cached results and background job data are stored in local Redis instances.

Inference requests are sent to the configured Ollama endpoint.

The intended configuration uses a local Ollama instance and does not require paid inference APIs.

Initial model downloads require network access.

Local deployment does not automatically provide encryption at rest or prevent other privileged local processes from accessing stored data.

## Threat Model

| Threat | Mitigation | Residual Risk |
|---|---|---|
| Unauthorized API requests | API key authentication | Shared credential compromise |
| Excessive requests | Redis rate limiting | Shared identity and counter eviction |
| Credential indexing | File exclusion and redaction | Unrecognized secret formats |
| Path traversal | Repository containment checks | Filesystem race conditions |
| Prompt injection | Instruction and data separation | Model noncompliance |
| Unauthorized model-driven writes | Read-only agent tools | Separate editing workflow misuse |
| Stale editing proposals | Original content hashes | External modification races |
| Unsafe webview rendering | CSP and text rendering | Incomplete application sandboxing |

## Deployment Recommendations

- Bind the API to localhost.
- Use a dedicated database for each indexed repository.
- Protect local database and API credentials.
- Keep PostgreSQL, Redis, Ollama, and Python dependencies updated.
- Review repositories for sensitive data before indexing.
- Synchronize the repository after redaction policy changes.
- Do not expose the service publicly without additional security controls.

## Current Security Limitations

- No multi-tenant isolation.
- No per-user authorization model.
- No comprehensive audit logging.
- No guaranteed prompt injection prevention.
- No comprehensive credential detection.
- No application-managed encryption at rest.
- No durable editing transaction recovery.

Additional authentication, authorization, TLS, isolation, and operational controls would be required for an unrestricted production deployment.