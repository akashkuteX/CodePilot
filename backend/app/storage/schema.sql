CREATE EXTENSION IF NOT EXISTS vector;

CREATE TABLE IF NOT EXISTS code_chunks (
    chunk_id TEXT PRIMARY KEY,
    file_path TEXT NOT NULL,
    symbol_name TEXT NOT NULL,
    chunk_type TEXT NOT NULL,
    start_line INTEGER NOT NULL,
    end_line INTEGER NOT NULL,
    code TEXT NOT NULL,
    content_hash TEXT NOT NULL,
    embedding VECTOR(384) NOT NULL,
    created_at TIMESTAMPTZ DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMPTZ DEFAULT CURRENT_TIMESTAMP
);

CREATE INDEX IF NOT EXISTS idx_code_chunks_file_path
ON code_chunks(file_path);

CREATE TABLE IF NOT EXISTS repository_snapshots (
    repo_path TEXT PRIMARY KEY,
    root_hash TEXT NOT NULL,
    file_hashes JSONB NOT NULL,
    policy_version TEXT NOT NULL DEFAULT '0',
    updated_at TIMESTAMPTZ DEFAULT CURRENT_TIMESTAMP
);

-- Migrate existing repository snapshots
ALTER TABLE repository_snapshots
ADD COLUMN IF NOT EXISTS policy_version TEXT NOT NULL DEFAULT '0';

-- Normalize source code and identifiers for lexical search
CREATE OR REPLACE FUNCTION code_search_normalize(value TEXT)
RETURNS TEXT
LANGUAGE SQL
IMMUTABLE
STRICT
PARALLEL SAFE
AS $$
    SELECT lower(
        regexp_replace(
            regexp_replace(
                value,
                '([a-z0-9])([A-Z])',
                '\1 \2',
                'g'
            ),
            '[^a-zA-Z0-9]+',
            ' ',
            'g'
        )
    );
$$;

-- Automatically maintain searchable code documents
ALTER TABLE code_chunks
ADD COLUMN IF NOT EXISTS search_vector TSVECTOR
GENERATED ALWAYS AS (
    setweight(
        to_tsvector('simple', code_search_normalize(symbol_name)),
        'A'
    ) ||
    setweight(
        to_tsvector('simple', code_search_normalize(file_path)),
        'B'
    ) ||
    setweight(
        to_tsvector('simple', code_search_normalize(code)),
        'C'
    )
) STORED;

-- Accelerate lexical search
CREATE INDEX IF NOT EXISTS idx_code_chunks_search_vector
ON code_chunks USING GIN(search_vector);

-- HNSW index for approximate cosine similarity search
CREATE INDEX IF NOT EXISTS idx_code_chunks_embedding
ON code_chunks
USING hnsw (embedding vector_cosine_ops)
WITH (m = 16, ef_construction = 64);