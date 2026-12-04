from psycopg.types.json import Jsonb

from .database import get_connection
from ..indexing.merkle_tree import MerkleTree


class SnapshotRepository:

    def get_snapshot(self, repo_path: str) -> MerkleTree | None:

        # Retrieve the last successful snapshot
        with get_connection() as conn:
            with conn.cursor() as cursor:

                cursor.execute(
                    """
                    SELECT file_hashes
                    FROM repository_snapshots
                    WHERE repo_path = %s
                    """,
                    (repo_path,)
                )

                row = cursor.fetchone()

        if row is None:
            return None

        return MerkleTree(row[0])

    def save_snapshot(
        self,
        repo_path: str,
        snapshot: MerkleTree,
        conn
    ) -> None:

        # Use the caller's transaction
        with conn.cursor() as cursor:

            cursor.execute(
                """
                INSERT INTO repository_snapshots (
                    repo_path,
                    root_hash,
                    file_hashes
                )
                VALUES (%s, %s, %s)
                ON CONFLICT (repo_path)
                DO UPDATE SET
                    root_hash = EXCLUDED.root_hash,
                    file_hashes = EXCLUDED.file_hashes,
                    updated_at = CURRENT_TIMESTAMP
                """,
                (
                    repo_path,
                    snapshot.root_hash,
                    Jsonb(snapshot.file_hashes)
                )
            )
    def get_root_hash(self, repo_path: str) -> str | None:

        # Retrieve only the indexed repository version
        with get_connection() as conn:
            with conn.cursor() as cursor:

                cursor.execute(
                    """
                    SELECT root_hash
                    FROM repository_snapshots
                    WHERE repo_path = %s
                    """,
                    (repo_path,)
                )

                row = cursor.fetchone()

        return row[0] if row else None