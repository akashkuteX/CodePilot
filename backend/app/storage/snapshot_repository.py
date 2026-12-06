from psycopg.types.json import Jsonb

from .database import get_connection
from ..indexing.merkle_tree import MerkleTree
from ..security.policy import REDACTION_POLICY_VERSION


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

        # Persist the snapshot and policy atomically
        with conn.cursor() as cursor:

            cursor.execute(
                """
                INSERT INTO repository_snapshots (
                    repo_path,
                    root_hash,
                    file_hashes,
                    policy_version
                )
                VALUES (%s, %s, %s, %s)
                ON CONFLICT (repo_path)
                DO UPDATE SET
                    root_hash = EXCLUDED.root_hash,
                    file_hashes = EXCLUDED.file_hashes,
                    policy_version = EXCLUDED.policy_version,
                    updated_at = CURRENT_TIMESTAMP
                """,
                (
                    repo_path,
                    snapshot.root_hash,
                    Jsonb(snapshot.file_hashes),
                    REDACTION_POLICY_VERSION
                )
            )

    def get_root_hash(self, repo_path: str) -> str | None:

        # Retrieve the indexed repository root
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

    def get_policy_version(
        self,
        repo_path: str,
        conn
    ) -> str | None:

        # Retrieve the previously applied security policy
        with conn.cursor() as cursor:

            cursor.execute(
                """
                SELECT policy_version
                FROM repository_snapshots
                WHERE repo_path = %s
                """,
                (repo_path,)
            )

            row = cursor.fetchone()

        return row[0] if row else None

    def get_index_version(
        self,
        repo_path: str
    ) -> tuple[str, str] | None:

        # Retrieve repository and policy versions together
        with get_connection() as conn:
            with conn.cursor() as cursor:

                cursor.execute(
                    """
                    SELECT root_hash, policy_version
                    FROM repository_snapshots
                    WHERE repo_path = %s
                    """,
                    (repo_path,)
                )

                row = cursor.fetchone()

        return (row[0], row[1]) if row else None