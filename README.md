# CodePilot

**A local-first, repository-aware AI coding assistant.**

CodePilot combines hybrid code retrieval, Retrieval-Augmented Generation (RAG), incremental repository indexing, local LLM inference, and agentic tool calling to provide context-aware software development assistance.

Accessible through a VS Code extension, REST API, and CLI. Built with open-source tools and local infrastructure, without paid LLM APIs.

## Features

- **Hybrid Code Search** — Dense vector retrieval and identifier-aware full-text search combined using Reciprocal Rank Fusion.
- **Repository-Aware Chat** — Context-grounded answers with navigable source citations.
- **Incremental Indexing** — Merkle trees, AST-based chunking, and selective embedding regeneration.
- **Inline Code Completion** — Low-latency fill-in-the-middle suggestions inside VS Code.
- **Agentic Workflows** — Bounded, read-only repository investigation through validated tool calling.
- **Human-Approved Editing** — Backend change proposals, unified diffs, approval enforcement, and rollback support.
- **Multi-Level Caching** — Redis-backed embedding, retrieval, and RAG response caching.
- **Background Processing** — Asynchronous indexing with persistent queues, retries, and job tracking.
- **Security and Reliability** — API authentication, secret redaction, rate limiting, and dependency readiness checks.

## Architecture

```mermaid
flowchart TD
    VS[VS Code Extension] --> API[FastAPI Backend]
    CLI[CLI] --> RET[Retrieval and RAG]
    CLI --> IDX[Incremental Indexer]

    API --> RET
    API --> IDX
    API --> AG[Agent Engine]
    API --> FIM[Inline Completion]
    API --> Q[(Redis Job Queue)]

    Q --> W[RQ Worker]
    W --> IDX

    IDX --> EMB[Embedding Service]
    IDX --> DB[(PostgreSQL + pgvector)]
    EMB --> DB

    RET --> EMB
    RET --> DB
    RET --> C[(Redis Cache)]
    RET --> LLM[Ollama]
    EMB --> C

    AG --> TOOLS[Repository Tools]
    TOOLS --> RET
    AG --> LLM
    FIM --> LLM
```

See [System Architecture](docs/architecture.md) for detailed component interactions and design decisions.

## Performance Highlights

| Metric | Observed Result |
|---|---:|
| Hybrid Recall@5 | 66.67% |
| Relative retrieval recall improvement | 12.50% |
| Average hybrid retrieval latency@5 | 79 ms |
| Warm code completion latency | 223.2 ms |
| Code completion latency reduction | 91.4% |
| RAG caching latency reduction | Up to 98.84% |
| Concurrent request throughput improvement | 2.25× |
| Embeddings regenerated for unchanged repositories | 0 |

Measurements are from local experiments, not production service-level guarantees. Hybrid retrieval improves coverage but reduces MRR compared with semantic-only retrieval.

See [Evaluation and Benchmarks](docs/evaluation.md) for methodology, complete results, and limitations.

## Technology Stack

| Layer | Technologies |
|---|---|
| Backend | Python, FastAPI, Pydantic |
| Code Intelligence | Python AST, Merkle Trees, SHA-256 |
| Embeddings | Sentence Transformers, all-MiniLM-L6-v2 |
| Retrieval | PostgreSQL, pgvector, Full-Text Search, RRF |
| Local Inference | Ollama, Qwen2.5-Coder, Qwen3 |
| Caching and Queues | Redis, RQ |
| Developer Interface | TypeScript, VS Code Extension API |
| Infrastructure | Docker Compose |
| Testing | Pytest, FastAPI TestClient |

## Getting Started

### Prerequisites

Python 3.10+, Git, Docker, Ollama, and optionally Node.js and VS Code for extension development.

```powershell
git clone https://github.com/akashkuteX/CodePilot.git
cd CodePilot

python -m venv .venv
.\.venv\Scripts\Activate.ps1

pip install -r backend/requirements.txt
Copy-Item .env.example .env
```

Configure the database password and API key in `.env`, initialize the database, and download the local models by following the [Installation Guide](docs/setup.md).

### CLI Usage

```powershell
# Index the repository
python cli.py index --path .

# Search the codebase
python cli.py search --query "How are embeddings generated?" --top-k 5

# Ask a repository-aware question
python cli.py chat --query "How does incremental indexing work?" --metrics
```

### Start the API

```powershell
python -m uvicorn backend.app.main:app --host 127.0.0.1 --port 8000
```

Interactive API documentation: http://127.0.0.1:8000/docs

### VS Code Extension

```powershell
cd extension
npm ci
npm run compile
cd ..

code --new-window --extensionDevelopmentPath="$PWD\extension" "$PWD"
```

Keep the backend running and configure the extension API key before making authenticated requests.

![Tests](https://img.shields.io/badge/tests-333%20passed-brightgreen)
![Python](https://img.shields.io/badge/Python-3.10%2B-blue)
![TypeScript](https://img.shields.io/badge/TypeScript-VS%20Code-blue)
![Inference](https://img.shields.io/badge/Inference-Local-orange)

## Documentation

| Document | Description |
|---|---|
| [Architecture](docs/architecture.md) | System design, components, and data flows |
| [Installation](docs/setup.md) | Environment setup, configuration, and troubleshooting |
| [Retrieval and RAG](docs/retrieval.md) | Indexing, embeddings, hybrid retrieval, and generation |
| [Agent and Editing](docs/agent.md) | Tool calling and human-approved editing |
| [VS Code Integration](docs/extension.md) | Extension architecture and inline completion |
| [Infrastructure](docs/infrastructure.md) | Caching, queues, and reliability |
| [Security](docs/security.md) | Authentication, redaction, and security boundaries |
| [API Reference](docs/api.md) | Endpoints, request contracts, and examples |
| [Evaluation](docs/evaluation.md) | Benchmarks, regression tests, and integration results |

## Current Limitations

- Python-focused code indexing and inline completion.
- Single-repository, local-first deployment.
- Agent tools are read-only; editing is a separate backend workflow.
- The VS Code extension runs in a development host and is not published to the Marketplace.
- Citation validation does not guarantee factual accuracy.
- Security controls are designed for trusted local development, not unrestricted public deployment.

## Inspiration

Inspired by *System Design for the LLM Era: Patterns and Principles for Production-Grade AI Architecture* by Sampriti Mitra.

## Author

**Akash Kute**

[Portfolio](https://www.akashkute.com) · [GitHub](https://github.com/akashkuteX) · [LinkedIn](https://www.linkedin.com/in/akash-kute)