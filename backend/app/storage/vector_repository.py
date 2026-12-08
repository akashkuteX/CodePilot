import numpy as np
import re

from .database import get_connection
from ..indexing.models import CodeChunk
from ..retrieval.models import EmbeddedChunk, SearchResult


class VectorRepository:

    LEXICAL_STOP_WORDS = frozenset({
        "a", "an", "the", "is", "are", "was", "were",
        "how", "what", "which", "where", "when", "why",
        "do", "does", "did", "can", "could", "would",
        "should", "to", "of", "in", "on", "for",
        "with", "by", "and", "or", "it", "this",
        "that", "from", "as", "be", "has", "have",
        "explain", "me", "about"
    })

    @classmethod
    def _build_lexical_query(cls, query: str) -> str:

        # Preserve exact identifier term matching
        is_identifier = bool(
            re.fullmatch(r"[a-zA-Z_][a-zA-Z0-9_]*", query.strip())
        )

        # Split camelCase and snake_case identifiers
        normalized = re.sub(
            r"([a-z0-9])([A-Z])",
            r"\1 \2",
            query
        )

        terms = re.findall(
            r"[a-zA-Z0-9]+",
            normalized.lower()
        )

        # Remove natural-language stop words
        if not is_identifier:
            terms = [
                term for term in terms
                if term not in cls.LEXICAL_STOP_WORDS
            ]

        # Remove duplicate terms
        terms = list(dict.fromkeys(terms))

        operator = " & " if is_identifier else " | "

        return operator.join(terms)
    
    def save_chunks(
        self,
        chunks: list[EmbeddedChunk],
        conn=None
    ) -> int:
        
        if not chunks:
            return 0

        # Preserve compatibility with existing callers
        if conn is None:
            with get_connection() as connection:
                return self.save_chunks(chunks, connection)

        # Insert new chunks or update existing ones
        query = """
            INSERT INTO code_chunks (
                chunk_id,
                file_path,
                symbol_name,
                chunk_type,
                start_line,
                end_line,
                code,
                content_hash,
                embedding
            )
            VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s)

            ON CONFLICT (chunk_id)
            DO UPDATE SET
                file_path = EXCLUDED.file_path,
                symbol_name = EXCLUDED.symbol_name,
                chunk_type = EXCLUDED.chunk_type,
                start_line = EXCLUDED.start_line,
                end_line = EXCLUDED.end_line,
                code = EXCLUDED.code,
                content_hash = EXCLUDED.content_hash,
                embedding = EXCLUDED.embedding,
                updated_at = CURRENT_TIMESTAMP
        """

        # Prepare database records
        values = [
            (
                item.chunk.chunk_id,
                item.chunk.file_path,
                item.chunk.symbol_name,
                item.chunk.chunk_type,
                item.chunk.start_line,
                item.chunk.end_line,
                item.chunk.code,
                item.chunk.content_hash,
                np.asarray(item.embedding, dtype=np.float32)
            )
            for item in chunks
        ]

        # Execute within the supplied transaction
        with conn.cursor() as cursor:
            cursor.executemany(query, values)

        return len(chunks)

    def count(self) -> int:

        # Count stored code chunks
        with get_connection() as conn:
            with conn.cursor() as cursor:
                cursor.execute("SELECT COUNT(*) FROM code_chunks")
                return cursor.fetchone()[0]

    def search(
        self,
        query_embedding: list[float],
        top_k: int = 5
    ) -> list[SearchResult]:

        if top_k <= 0:
            raise ValueError("top_k must be positive")

        # Retrieve chunks ordered by cosine distance
        sql = """
            SELECT
                chunk_id,
                file_path,
                symbol_name,
                chunk_type,
                start_line,
                end_line,
                code,
                content_hash,
                1 - (embedding <=> %s) AS score
            FROM code_chunks
            ORDER BY embedding <=> %s
            LIMIT %s;
        """

        vector = np.asarray(
            query_embedding,
            dtype=np.float32
        )

        with get_connection() as conn:
            with conn.cursor() as cursor:
                cursor.execute(sql, (vector, vector, top_k))
                rows = cursor.fetchall()

        # Convert database rows into search results
        return [
            SearchResult(
                chunk=CodeChunk(
                    chunk_id=row[0],
                    file_path=row[1],
                    symbol_name=row[2],
                    chunk_type=row[3],
                    start_line=row[4],
                    end_line=row[5],
                    code=row[6],
                    content_hash=row[7]
                ),
                score=float(row[8])
            )
            for row in rows
        ]
    def lexical_search(
        self,
        query: str,
        top_k: int = 5
    ) -> list[SearchResult]:

        if not query.strip():
            raise ValueError("Query cannot be empty")

        if top_k <= 0:
            raise ValueError("top_k must be positive")

        lexical_query = self._build_lexical_query(query)

        if not lexical_query:
            return []

        # Normalize query and retrieve lexical matches
        sql = """
            WITH search_query AS (
                SELECT to_tsquery('simple', %s) AS query
            )
            SELECT
                chunk_id,
                file_path,
                symbol_name,
                chunk_type,
                start_line,
                end_line,
                code,
                content_hash,
                ts_rank(search_vector, search_query.query) AS score
            FROM code_chunks
            CROSS JOIN search_query
            WHERE search_vector @@ search_query.query
            ORDER BY score DESC, chunk_id ASC
            LIMIT %s;
        """

        # Execute parameterized lexical search
        with get_connection() as conn:
            with conn.cursor() as cursor:
                cursor.execute(sql, (lexical_query, top_k))
                rows = cursor.fetchall()

        # Convert database rows into search results
        return [
            SearchResult(
                chunk=CodeChunk(
                    chunk_id=row[0],
                    file_path=row[1],
                    symbol_name=row[2],
                    chunk_type=row[3],
                    start_line=row[4],
                    end_line=row[5],
                    code=row[6],
                    content_hash=row[7]
                ),
                score=float(row[8])
            )
            for row in rows
        ]
    def get_chunk_metadata(self, conn) -> dict:

        with conn.cursor() as cursor:

            # Retrieve metadata without loading embeddings
            cursor.execute("""
                SELECT
                    chunk_id,
                    file_path,
                    content_hash,
                    start_line,
                    end_line
                FROM code_chunks
            """)

            return {
                row[0]: {
                    "file_path": row[1],
                    "content_hash": row[2],
                    "start_line": row[3],
                    "end_line": row[4]
                }
                for row in cursor.fetchall()
            }

    def delete_chunks(
        self,
        chunk_ids: list[str],
        conn
    ) -> int:

        if not chunk_ids:
            return 0

        with conn.cursor() as cursor:

            # Delete chunks that no longer exist
            cursor.execute(
                """
                DELETE FROM code_chunks
                WHERE chunk_id = ANY(%s)
                """,
                (chunk_ids,)
            )

            return cursor.rowcount

    def update_metadata(
        self,
        chunks: list[CodeChunk],
        conn
    ) -> int:

        if not chunks:
            return 0

        with conn.cursor() as cursor:

            # Update source locations while preserving embeddings
            cursor.executemany(
                """
                UPDATE code_chunks
                SET start_line = %s,
                    end_line = %s,
                    updated_at = CURRENT_TIMESTAMP
                WHERE chunk_id = %s
                """,
                [
                    (
                        chunk.start_line,
                        chunk.end_line,
                        chunk.chunk_id
                    )
                    for chunk in chunks
                ]
            )

            return cursor.rowcount