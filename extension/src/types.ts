// Request payload for search and chat
export interface QueryRequest {
    query: string;
    top_k?: number;
}


// Backend health status
export interface HealthResponse {
    status: string;
}


// Incremental indexing statistics
export interface IndexResponse {
    added_files: number;
    modified_files: number;
    deleted_files: number;
    unchanged_files: number;
    generated_embeddings: number;
    reused_embeddings: number;
    deleted_chunks: number;
    updated_metadata: number;
    total_latency: number;
}


// Individual semantic search result
export interface SearchResult {
    file_path: string;
    symbol_name: string;
    start_line: number;
    end_line: number;
    code: string;
    score: number;
}


// Collection of semantic search results
export interface SearchResponse {
    results: SearchResult[];
}


// Source reference returned by RAG
export interface Source {
    source_id: number;
    file_path: string;
    symbol_name: string;
    start_line: number;
    end_line: number;
}


// Citation validation results
export interface CitationResponse {
    valid_citations: number[];
    invalid_citations: number[];
    has_citations: boolean;
}


// RAG pipeline performance metrics
export interface MetricsResponse {
    retrieved_chunks: number;
    relevant_chunks: number;
    estimated_context_tokens: number;
    retrieval_latency: number;
    augmentation_latency: number;
    generation_latency: number;
    validation_latency: number;
    total_latency: number;
}


// Complete RAG response
export interface ChatResponse {
    answer: string;
    sources: Source[];
    citations: CitationResponse;
    metrics: MetricsResponse;
}