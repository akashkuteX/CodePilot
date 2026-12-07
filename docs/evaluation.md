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