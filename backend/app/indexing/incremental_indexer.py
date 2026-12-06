from pathlib import Path
from time import perf_counter

from .snapshot import create_snapshot
from .merkle_tree import MerkleTree
from .change_detector import detect_changes
from .chunker import CodeChunker
from .models import IndexingResult

from ..embeddings.service import EmbeddingService
from ..storage.vector_repository import VectorRepository
from ..storage.snapshot_repository import SnapshotRepository
from ..storage.database import get_connection
from ..retrieval.models import EmbeddedChunk
from ..security.policy import REDACTION_POLICY_VERSION


class IncrementalIndexer:

    def __init__(
        self,
        embedding_service: EmbeddingService,
        vector_repository: VectorRepository,
        snapshot_repository: SnapshotRepository
    ):

        self.embedding_service = embedding_service
        self.vector_repository = vector_repository
        self.snapshot_repository = snapshot_repository
        self.chunker = CodeChunker()

    def index(self, repo_path: str) -> IndexingResult:

        start = perf_counter()
        root = Path(repo_path).resolve()
        repo_path = str(root)

        # Generate the current repository snapshot
        current = create_snapshot(repo_path)

        with get_connection() as conn:

            # Prevent simultaneous incremental indexing
            with conn.cursor() as cursor:
                cursor.execute(
                    "SELECT pg_advisory_xact_lock(4102)"
                )

                # Enforce single-repository indexing
                cursor.execute("""
                    SELECT repo_path
                    FROM repository_snapshots
                    WHERE repo_path != %s
                    LIMIT 1
                """, (repo_path,))

                if cursor.fetchone():
                    raise ValueError(
                        "Only one repository is supported"
                    )

            previous = self.snapshot_repository.get_snapshot(
                repo_path
            )

            first_sync = previous is None

            # Retrieve the previously applied security policy
            previous_policy = (
                self.snapshot_repository.get_policy_version(
                    repo_path,
                    conn
                )
            )

            # Detect security policy changes
            policy_changed = (
                previous_policy != REDACTION_POLICY_VERSION
            )

            full_sync = first_sync or policy_changed

            if first_sync:
                previous = MerkleTree({})

            changes = detect_changes(previous, current)

            result = IndexingResult(
                added_files=len(changes.added),
                modified_files=len(changes.modified),
                deleted_files=len(changes.deleted),
                unchanged_files=len(changes.unchanged)
            )

            # Skip only when source and policy are unchanged
            if not full_sync and (
                previous.root_hash == current.root_hash
            ):
                result.total_latency = perf_counter() - start
                return result

            existing = self.vector_repository.get_chunk_metadata(
                conn
            )

            # Reprocess all files when the policy changes
            if full_sync:
                changed_files = set(current.file_hashes)
            else:
                changed_files = set(
                    changes.added + changes.modified
                )

            affected_files = changed_files | set(
                changes.deleted
            )

            new_chunks = []
            metadata_updates = []
            current_ids = set()

            # Process files requiring synchronization
            for file_path in sorted(changed_files):

                chunks = self.chunker.chunk_file(
                    root / file_path,
                    root
                )

                for chunk in chunks:

                    current_ids.add(chunk.chunk_id)

                    old = existing.get(chunk.chunk_id)

                    # Rebuild embeddings for changed code or policy
                    if full_sync or old is None or (
                        old["content_hash"] != chunk.content_hash
                    ):
                        new_chunks.append(chunk)

                    else:
                        result.reused_embeddings += 1

                        # Detect shifted source locations
                        if (
                            old["start_line"] != chunk.start_line
                            or old["end_line"] != chunk.end_line
                        ):
                            metadata_updates.append(chunk)

            # Remove obsolete and newly excluded chunks
            deleted_ids = [
                chunk_id
                for chunk_id, metadata in existing.items()
                if (
                    full_sync
                    or metadata["file_path"] in affected_files
                )
                and chunk_id not in current_ids
            ]

            # Generate embeddings for sanitized chunks
            embedded_chunks = []

            if new_chunks:

                embeddings = self.embedding_service.embed_batch(
                    [chunk.code for chunk in new_chunks]
                )

                if len(embeddings) != len(new_chunks):
                    raise RuntimeError(
                        "Embedding count mismatch"
                    )

                embedded_chunks = [
                    EmbeddedChunk(chunk, embedding)
                    for chunk, embedding in zip(
                        new_chunks, embeddings
                    )
                ]

            # Reject changes made during indexing
            verified = create_snapshot(repo_path)

            if verified.root_hash != current.root_hash:
                raise RuntimeError(
                    "Repository changed during indexing. Retry."
                )

            # Synchronize chunks and snapshot atomically
            result.generated_embeddings = (
                self.vector_repository.save_chunks(
                    embedded_chunks, conn
                )
            )

            result.deleted_chunks = (
                self.vector_repository.delete_chunks(
                    deleted_ids, conn
                )
            )

            result.updated_metadata = (
                self.vector_repository.update_metadata(
                    metadata_updates, conn
                )
            )

            # Persist the snapshot with the current policy
            self.snapshot_repository.save_snapshot(
                repo_path,
                current,
                conn
            )

        result.total_latency = perf_counter() - start

        return result