# CodePilot — Evaluation Report

## Baseline V1

### 1. Evaluation Environment

- Hardware: NVIDIA GTX 1650 Ti, 4 GB VRAM, 16 GB RAM
- Generation model: Qwen2.5-Coder 3B
- Embedding model: all-MiniLM-L6-v2
- Embedding dimensions: 384
- Vector database: PostgreSQL with pgvector
- Inference runtime: Ollama
- Retrieval strategy: Cosine similarity
- Default retrieval depth: 5

### 2. Evaluation Dataset

The evaluation dataset contains 30 manually curated repository-specific questions:

- 27 answerable questions
- 3 unanswerable questions
- 62 expected facts across answerable questions
- Ground-truth source file and symbol references

Evaluation artifacts are excluded from repository indexing to prevent answer leakage.

### 3. Retrieval Evaluation

| Metric | K=3 | K=5 | K=10 |
|---|---:|---:|---:|
| Precision | 17.28% | 13.33% | 7.41% |
| Recall | 48.15% | 62.96% | 70.37% |
| MRR | 0.3704 | 0.4056 | 0.4139 |
| Hit Rate | 48.15% | 62.96% | 70.37% |

Average retrieval latency at K=10: 101 ms.

Increasing retrieval depth improves recall but introduces additional irrelevant context. K=5 remains the provisional default.

The benchmark evaluates prefixes of the top-10 results rather than independent searches for each K.

### 4. Generation Evaluation

| Metric | Result |
|---|---:|
| Successful API requests | 30/30 |
| Expected fact coverage (micro) | 70.97% |
| Expected fact coverage (macro) | 74.69% |
| Expected facts covered | 44/62 |
| Answers covering all expected facts | 15/27 |
| Citation presence on answerable questions | 33.33% |
| Citation identifier validity | 100% |
| Correct abstention | 2/3 |
| Average response latency | 8.147s |
| Faithfulness | Not measured |
| Formal answer relevance | Not measured |

Expected fact coverage was manually assessed. Complete fact coverage does not guarantee the absence of additional incorrect claims.

Citation identifier validity measures whether referenced source identifiers exist, not whether those sources substantiate the generated claims.

### 5. Latency Breakdown

| Stage | Average latency |
|---|---:|
| Retrieval | 180.57 ms |
| Context augmentation | 0.064 ms |
| LLM generation | 7,839.72 ms |
| Citation validation | 0.022 ms |
| Other internal overhead | 118.01 ms |
| Total internal latency | 8,138.38 ms |

LLM generation accounts for approximately 96.33% of measured internal processing latency.

### 6. Concurrent Performance

Five repository questions were executed sequentially and concurrently against the local API.

| Metric | Sequential | Concurrent |
|---|---:|---:|
| Concurrency | 1 | 5 |
| Average latency | ~7.75s | 10.23s |
| Throughput | ~0.129 req/s | 0.2904 req/s |
| Batch duration | ~38.74s | 17.22s |
| Maximum latency | 10.54s | 17.22s |

Observed results:

- 2.25x throughput improvement
- 32% increase in average request latency
- Approximately 55.6% reduction in batch completion time
- Zero concurrent request failures
- Zero concurrent rate-limit rejections

Sequential estimates are reconstructed from rounded comparison ratios.

### 7. Identified Limitations

- Semantic retrieval occasionally selects unrelated implementation components.
- Test code can distract the generation model from production behavior.
- Exact-symbol relevance labels can underestimate useful parent-class retrieval.
- Generated responses frequently omit citations.
- Unsupported questions can produce hallucinated implementation details.
- Faithfulness cannot be reliably measured without the exact retrieved source context.
- Five-request performance benchmarks do not establish production capacity.
- Time to first token is not measured because the chat API is non-streaming.
- Cache-disabled configuration should be verified before interpreting performance as uncached inference.

### 8. Future Improvements

- Hybrid semantic and lexical retrieval
- Retrieval reranking
- Parent-child chunk relevance labeling
- Improved answerability detection
- Stronger citation enforcement
- Claim-level faithfulness evaluation
- Streaming responses
- Larger concurrency and sustained-load benchmarks

### 9. Reproducing the Benchmarks

Run retrieval evaluation:

```bash
python -m backend.app.evaluation.runner
```

Run generation evaluation with the API server running:

```bash
python -m backend.app.evaluation.generation_runner
```

Run performance evaluation:

```bash
python -m backend.app.evaluation.performance_runner
```

Run regression tests:

```bash
python -m pytest backend/tests/ -q
```

### 10. Conclusion

CodePilot demonstrates a functional local-first RAG architecture with repository indexing, semantic retrieval, answer generation, citation validation, and concurrent request handling.

The evaluation establishes a reproducible initial baseline and identifies measurable opportunities for improving retrieval quality, generation reliability, and inference performance.

These results represent preliminary local benchmarks rather than production service-level guarantees.

## Experimental Environment

All experiments were conducted using local infrastructure.

| Component | Configuration |
|---|---|
| Operating system | Windows 11 |
| GPU | NVIDIA GTX 1650 Ti |
| GPU memory | 4 GB |
| System memory | Approximately 16 GB |
| Inference | Ollama |
| Database | PostgreSQL with pgvector |
| Caching and queues | Redis and RQ |

Results represent local engineering experiments rather than production service-level guarantees.

## Inline Completion Performance

| Metric | Baseline | Optimized |
|---|---:|---:|
| Mean backend latency | 2,583.4 ms | 223.2 ms |
| Latency reduction | — | 91.4% |
| Speedup | — | 11.6x |

The optimization combined persistent HTTPX connection reuse with disabled environment proxy configuration.

The baseline used five sequential requests. Three recorded optimized warm requests measured 177.56 ms, 222.90 ms, and 269.07 ms.

The individual contributions of connection reuse and proxy configuration were not isolated.

The estimated latency including the 350 ms extension debounce is approximately 573 ms. This excludes additional transport and rendering overhead.

## RAG Caching Performance

| Experiment | Uncached | Cached | Reduction |
|---|---:|---:|---:|
| Initial paired query | 13.16 s | 214.71 ms | 98.37% |
| Post-indexing mean | 6.35 s | 73.66 ms | 98.84% |

The fastest observed cache hit was 66.04 ms.

These experiments used small local samples. Model warm-up and runtime conditions may influence observed latency.

### Repository Version Integration

A controlled integration experiment indexed a temporary Python function returning a discount percentage.

The initial function applied a 15% discount. After changing the implementation to 25% and synchronizing the repository, the RAG response reflected the updated value.

| Request | Observed Result | Total Pipeline Latency |
|---|---|---:|
| Initial query | Correct 15% discount | 29.868 s |
| Repeated query | Correct 15% discount | 0.577 s |
| Query after modification and indexing | Correct 25% discount | 3.556 s |

The repeated request recorded zero retrieval, augmentation, generation, and citation validation latency, consistent with a RAG cache hit.

The experiment demonstrated that repository synchronization and version-aware caching can return updated source-grounded answers after code changes.

The initial and subsequent requests may have experienced different model residency conditions.

## Incremental Indexing Verification

Controlled repository modifications were used to verify selective embedding generation.

| Scenario | Observed Behavior |
|---|---|
| Added Python file containing three functions | Three embeddings generated |
| Modified one function | One embedding generated, two reused |
| Deleted temporary source file | Three stale chunks removed |
| Repeated indexing of unchanged repository | Zero redundant embeddings generated |

The implementation avoids unnecessary embedding generation but still scans and hashes repository files.

A formal comparison against full repository reindexing has not been performed.

## Background Processing Performance

| Metric | Observed Result |
|---|---:|
| Asynchronous submission latency | 238 ms |
| Initial queue waiting time | 47.72 ms |
| Initial worker execution | 18.57 s |
| Initial indexing pipeline execution | 8.36 s |
| Successful execution after database recovery | 12.68 s |
| Unchanged repository synchronization | 6.156 s |

Asynchronous submission reduces client blocking time rather than underlying indexing execution time.

Worker execution can include model initialization and processing overhead outside the measured indexing pipeline.

### Background Failure Recovery

PostgreSQL was intentionally stopped during a background indexing experiment.

| Reliability Metric | Observed Result |
|---|---|
| Total execution attempts | 3 |
| Automatic retries | 2 |
| Failure lifecycle duration | 40.04 s |
| Job identifier preserved | Yes |
| Failed job registry entry | Confirmed |
| Sanitized failure response | Confirmed |
| Successful new job after database recovery | Confirmed |
| Worker restart required | No |

The original failed job remained failed after dependency recovery.

These observations do not establish exactly-once execution or comprehensive crash safety.

## Agent Execution Observations

| Metric | Initial Experiment | Revised Configuration |
|---|---:|---:|
| Total latency | 57.13 s | 9.70 s |
| Model iterations | 3 | 2 |
| Successful tool calls | 1/2 | 1/1 |

The revised configuration used improved tool descriptions and prompt instructions.

These are individual observations rather than a controlled statistical benchmark.

A separate experiment successfully read the requested source file but generated an incorrect FIM example.

Tool execution success does not guarantee answer faithfulness.

## Automated Regression Testing

The backend regression suite contains 333 collected tests.

The suite covers:

- Repository scanning and AST chunking.
- Embedding generation and similarity.
- Merkle snapshots and incremental indexing.
- Semantic, lexical, and hybrid retrieval.
- Reciprocal Rank Fusion.
- Context construction and citation validation.
- API request and response contracts.
- Inline completion.
- Agent tools and execution limits.
- Editing proposals and rollback.
- Cache keys and serialization.
- Background job submission and status retrieval.
- Authentication and rate limiting.
- Secret redaction.
- Dependency health and readiness.
- Evaluation metrics and benchmark utilities.

Run the regression suite:

```powershell
python -m pytest backend/tests/ -q
```

Collect tests without executing them:

```powershell
python -m pytest --collect-only -q
```

The collected test count does not independently establish that every test passes.

## End-to-End Integration Verification

Manual integration scenarios exercised the complete local application stack.

| Scenario | Reported Result |
|---|---|
| Infrastructure startup and readiness | Passed |
| Incremental indexing and stale chunk removal | Passed |
| RAG generation and cache invalidation | Passed |
| Read-only agent investigation | Passed |
| Fill-in-the-middle completion | Passed |
| Asynchronous indexing and result retrieval | Passed |
| Authentication and dependency failure handling | Passed |
| VS Code integration and source navigation | Passed |

### Dependency Failure Handling

The PostgreSQL failure scenario verified that application liveness and dependency readiness are distinct.

The application remained live while readiness reported an unavailable dependency. Repository-aware requests failed during the database outage and recovered after PostgreSQL was restored.

The experiment did not specifically isolate suppression of a previously cached answer during the outage.

### Fresh Installation Verification

A separate local repository clone was configured with:

- An independent Python virtual environment.
- Separate PostgreSQL and Redis instances.
- Independent database credentials.
- A separate API port.
- Shared local Ollama inference.

The fresh installation passed the