# VS Code Integration and Inline Completion

## Overview

The CodePilot VS Code extension provides repository-aware chat, code search, source navigation, repository synchronization, and inline Python code completion.

The extension is implemented in TypeScript using the VS Code Extension API.

## Extension Architecture

```mermaid
flowchart TD
    UI[Webview Sidebar] <-->|Messages| HOST[Extension Host]
    HOST --> CLIENT[Typed HTTP Client]
    CLIENT <-->|Authenticated HTTP| API[FastAPI Backend]

    HOST --> NAV[Source Navigator]
    NAV --> EDITOR[VS Code Editor]

    EDITOR --> INLINE[Inline Completion Provider]
    INLINE --> CLIENT

    SECRET[VS Code SecretStorage] --> CLIENT
```

The webview handles presentation while the extension host manages backend communication, credential storage, and editor interactions.

## Extension Components

| Component | Responsibility |
|---|---|
| `extension.ts` | Extension activation and command registration |
| `apiClient.ts` | Typed backend communication |
| `chatViewProvider.ts` | Sidebar lifecycle and message handling |
| `sourceNavigator.ts` | Validated source navigation |
| `inlineCompletionProvider.ts` | Inline suggestion generation |
| `debounce.ts` | Request scheduling |
| `types.ts` | Client-side response contracts |
| `media/main.js` | Webview interaction |
| `media/styles.css` | Webview presentation |

## Repository-Aware Sidebar

The sidebar supports:

- Backend connectivity checks.
- Repository synchronization.
- Semantic and hybrid code search.
- Repository-aware chat.
- Source citations.
- Retrieval and generation metrics.
- Clickable source navigation.

Repository synchronization currently uses the synchronous indexing endpoint.

Background indexing and agent execution are available through the REST API but are not integrated into the sidebar.

## Source Navigation

Search results and valid citations contain repository-relative file paths and source line ranges.

The navigator validates:

- Workspace availability.
- Relative file paths.
- Workspace containment.
- Symbolic-link resolution.
- Source line ranges.

AST line numbers are converted from one-based source positions to zero-based VS Code editor positions.

Navigation executes locally without another backend request.

The workspace must correspond to the indexed repository. Outdated source positions may require repository synchronization.

## Inline Code Completion

CodePilot uses fill-in-the-middle (FIM) generation to produce code between the existing prefix and suffix of an editor document.

```mermaid
sequenceDiagram
    participant E as VS Code Editor
    participant P as Completion Provider
    participant A as FastAPI
    participant C as Completion Service
    participant O as Ollama

    E->>P: Document change
    P->>P: Debounce and capture document version
    P->>A: Prefix and suffix
    A->>C: Generate completion
    C->>C: Construct FIM prompt
    C->>O: Local inference
    O-->>C: Generated code
    C-->>A: Completion and metrics
    A-->>P: Response
    P->>P: Validate cancellation and document version
    P-->>E: Inline ghost text
```

### FIM Prompt Format

The completion model receives a prompt containing model-specific prefix, suffix, and middle tokens.

```text
<|fim_prefix|>existing prefix
<|fim_suffix|>existing suffix
<|fim_middle|>
```

The model generates the missing middle portion.

Unlike repository-aware chat, inline completion does not require vector retrieval or repository indexing.

### Completion Configuration

| Parameter | Value |
|---|---|
| Model | qwen2.5-coder:0.5b-base |
| Context window | 2,048 tokens |
| Generation budget | 32 tokens |
| Temperature | 0.1 |
| Model keep-alive | 10 minutes |
| Extension debounce | 350 ms |
| Maximum prefix | 3,000 characters |
| Maximum suffix | 1,000 characters |

### Latency Optimization

The completion service uses a persistent HTTPX client with environment proxy configuration disabled for local Ollama requests.

Connection reuse reduces repeated HTTP client initialization and connection overhead.

The client is closed during application shutdown.

A nonblocking concurrency lock prevents overlapping completion requests through the same service instance. Busy requests return HTTP 429.

### Cancellation and Stale Results

The extension uses cancellation signals and document version checks to discard suggestions that are no longer applicable.

Client-side cancellation does not guarantee cancellation of inference already running on the backend.

## Security

The extension uses:

- VS Code SecretStorage for API credentials.
- Nonce-based Content Security Policy.
- Text-only rendering of model-generated content.
- Validated webview message handling.
- Workspace path containment checks.
- Request timeouts.

These controls reduce common security risks but do not establish a complete filesystem or browser sandbox.

## Running the Extension

Start the backend using the [Installation Guide](setup.md).

From the repository root:

```powershell
cd extension
npm ci
npm run compile
cd ..

code --new-window --extensionDevelopmentPath="$PWD\extension" "$PWD"
```

Configure the API key through the extension's credential configuration.

Open the CodePilot sidebar and verify backend connectivity.

To test inline completion, open a Python file and type:

```python
def is_even(number):
```

Press Enter and pause. Accept an available inline suggestion using Tab.

## Performance

Local completion optimization experiments measured:

| Metric | Before | After |
|---|---:|---:|
| Mean backend latency | 2,583.4 ms | 223.2 ms |
| Latency reduction | — | 91.4% |
| Speedup | — | 11.6x |

The estimated optimized latency including the configured debounce is approximately 573 ms, excluding additional transport and rendering overhead.

These measurements are preliminary local observations, not production latency guarantees.

See [Evaluation](evaluation.md) for benchmark methodology and limitations.

## Current Limitations

- Python-focused inline completion.
- Single local workspace.
- No Marketplace publication.
- No integrated agent execution interface.
- No integrated editing approval interface.
- No background job status interface.
- Client cancellation does not guarantee backend inference cancellation.
- Cold model initialization can substantially increase latency.