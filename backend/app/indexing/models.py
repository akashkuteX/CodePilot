from dataclasses import dataclass


@dataclass
class CodeChunk:
    chunk_id: str
    file_path: str
    symbol_name: str
    chunk_type: str
    start_line: int
    end_line: int
    code: str
    content_hash: str

@dataclass
class IndexingResult:

    added_files: int = 0
    modified_files: int = 0
    deleted_files: int = 0
    unchanged_files: int = 0

    generated_embeddings: int = 0
    reused_embeddings: int = 0
    deleted_chunks: int = 0
    updated_metadata: int = 0

    total_latency: float = 0.0