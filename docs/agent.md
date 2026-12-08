# Agentic Workflows and Controlled Editing

## Overview

CodePilot provides two separate subsystems for repository investigation and controlled source-code modification.

The agent performs read-only investigation through validated tool calls. The editing subsystem manages explicit change proposals and human approval.

The agent cannot directly invoke the editing executor.

## Agent Architecture

```mermaid
flowchart TD
    U[User Request] --> A[Agent Engine]
    A --> M[Local Tool-Calling Model]
    M --> D{Tool Calls Requested?}

    D -->|Yes| V[Validate Tool Arguments]
    V --> T[Execute Registered Tool]
    T --> R[Bound Tool Result]
    R --> H[Update Conversation History]
    H --> A

    D -->|No| F[Return Final Answer]
    A -->|Execution Limit Reached| I[Return Incomplete Result]
```

Unlike the fixed RAG pipeline, the agent can dynamically select repository tools and use their results to determine subsequent actions.

## Model Configuration

| Parameter | Configuration |
|---|---|
| Model | qwen3:1.7b |
| Inference provider | Ollama |
| Interface | Native chat tool calling |
| Temperature | 0 |
| Context window | 4,096 tokens |
| Generation budget | 512 tokens |
| Thinking mode | Disabled |

## Available Tools

| Tool | Arguments | Responsibility |
|---|---|---|
| `search_code` | query, top_k | Retrieve relevant indexed code |
| `read_file` | file_path | Read an allowed Python source file |
| `list_files` | None | Discover supported repository files |
| `find_references` | symbol | Locate textual symbol references |

The tool registry validates tool names and arguments using strict Pydantic schemas.

Unknown tools and invalid arguments are rejected.

Repository search uses the configured retrieval engine. File reading and reference discovery operate on the local filesystem.

Textual reference matching is not equivalent to language-server symbol resolution or static dependency analysis.

## Execution Boundaries

| Parameter | Limit |
|---|---:|
| Maximum model iterations | 5 |
| Maximum tool calls | 8 |
| Maximum tool result preview | Approximately 2,500 characters |
| Maximum serialized history | 7,000 characters |
| Search top_k | 1–5 |
| Maximum file read output | 6,000 characters |
| Maximum discovered files returned | 100 |
| Maximum references returned | 20 |

These limits prevent unbounded execution and excessive context growth.

The agent records tool execution traces and latency measurements.

An execution trace indicates whether a tool ran successfully. It does not establish the correctness of the final answer.

## Repository Access Controls

Repository tools enforce:

- Allowed-file checks.
- Repository-relative paths.
- Path containment validation.
- Sensitive file exclusions.
- Source redaction.
- Bounded file reads and tool outputs.

Tool results are treated as untrusted data.

The agent does not expose shell execution, arbitrary network requests, or automatic file modification tools.

## Agent API

The agent is accessible through:

`POST /agent`

Example request:

```json
{
  "query": "Inspect the incremental indexing implementation and explain how unchanged embeddings are reused."
}
```

The response contains:

| Field | Description |
|---|---|
| `answer` | Final model response |
| `iterations` | Number of model iterations |
| `tool_calls` | Tool execution traces |
| `total_latency` | Total execution time |
| `completed` | Whether a final response was produced |

A completed execution is not equivalent to independently verified task success.

See [API Reference](api.md) for authentication and request examples.

## Human-Approved Editing

The editing subsystem supports controlled modification of existing Python files through immutable change proposals.

It is currently a backend service workflow rather than an integrated agent or extension feature.

```mermaid
flowchart TD
    A[Requested File Replacements] --> B[Validate Paths and Python Syntax]
    B --> C[Capture Original Content Hashes]
    C --> D[Generate Unified Diffs]
    D --> E[Pending Proposal]

    E --> F{Human Decision}

    F -->|Reject| G[Rejected]
    F -->|Approve| H[Approved]

    H --> I[Claim Execution]
    I --> J[Validate Original Hashes]
    J --> K[Back Up Original Content]
    K --> L[Replace Files]

    L -->|Success| M[Applied]
    L -->|Failure| N[Best-Effort Rollback]
    N --> O[Failed]
    J -->|Stale Content| O
```

### Editing Components

| Component | Responsibility |
|---|---|
| `models.py` | Immutable proposal representations |
| `proposal_service.py` | Path, syntax, and content validation |
| `diff_service.py` | Deterministic unified diff generation |
| `proposal_store.py` | Proposal storage and lifecycle transitions |
| `executor.py` | Approval enforcement and controlled file replacement |

### Proposal Lifecycle

```mermaid
stateDiagram-v2
    [*] --> Pending
    Pending --> Approved
    Pending --> Rejected
    Approved --> Applying
    Applying --> Applied
    Applying --> Failed
```

A thread-safe proposal store manages lifecycle transitions.

An executor lock serializes file modification operations through the same executor instance.

### Stale Proposal Detection

Each proposal captures hashes of the original file contents.

Before applying changes, the executor compares current file hashes with the original proposal hashes.

If the source files changed after proposal creation, execution is rejected rather than silently overwriting newer content.

### File Replacement and Rollback

The executor:

1. Verifies that the proposal has been approved.
2. Validates original content hashes.
3. Retains original file bytes.
4. Writes replacement content to temporary files.
5. Uses `os.replace()` for atomic individual file replacement.
6. Attempts to restore previously modified files if execution fails.

Successfully applied proposals return their existing result on repeated application requests.

Individual file replacement is atomic, but the complete multi-file operation is not a database-style transaction.

### Editing Constraints

- Maximum of three existing Python files per proposal.
- Maximum of 6,000 characters per replacement.
- UTF-8 source files.
- No new file creation.
- No file deletion.
- No shell execution.
- Explicit approval required.
- Python syntax validation before application.

AST validation establishes syntactic validity, not semantic correctness or security.

## Failure and Security Boundaries

The editing subsystem uses process-local locks and in-memory proposal storage.

Consequently:

- Pro