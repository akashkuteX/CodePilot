import hashlib
import os
import stat
import tempfile

from pathlib import Path
from threading import Lock

from backend.app.editing.models import (
    ChangeProposal,
    ProposalStatus
)

from backend.app.editing.proposal_store import ProposalStore
from backend.app.indexing.scanner import scan_repository


class ProposalExecutor:

    def __init__(
        self,
        repo_path: str,
        store: ProposalStore
    ):
        self.root = Path(repo_path).resolve()
        self.store = store
        self._execution_lock = Lock()

    # Validate the target against repository boundaries
    def _resolve_file(
        self,
        file_path: str,
        allowed_files: set[Path]
    ) -> Path:

        requested = Path(file_path)

        if requested.is_absolute() or requested.drive:
            raise ValueError("Absolute paths are not allowed.")

        target = (self.root / requested).resolve()

        if not target.is_relative_to(self.root):
            raise ValueError("Path outside repository.")

        if target not in allowed_files:
            raise ValueError("File is not allowed for editing.")

        return target

    # Calculate the current content hash
    @staticmethod
    def _hash(content: bytes) -> str:
        return hashlib.sha256(content).hexdigest()

    # Replace a file using a temporary file
    @staticmethod
    def _atomic_write(
        target: Path,
        content: bytes
    ) -> None:

        temp_path = None

        try:
            with tempfile.NamedTemporaryFile(
                mode="wb",
                dir=target.parent,
                delete=False
            ) as temp:

                temp_path = Path(temp.name)

                temp.write(content)
                temp.flush()

                os.fsync(temp.fileno())

            # Preserve basic file permissions
            os.chmod(
                temp_path,
                stat.S_IMODE(target.stat().st_mode)
            )

            os.replace(temp_path, target)

        finally:
            if temp_path is not None:
                temp_path.unlink(missing_ok=True)

    # Apply an approved proposal
    def apply(self, proposal_id: str) -> ChangeProposal:

        with self._execution_lock:

            existing = self.store.get(proposal_id)

            # Return the existing result for duplicate requests
            if existing.status == ProposalStatus.APPLIED:
                return existing

            proposal = self.store.begin_apply(proposal_id)

            backups = {}
            replacements = {}
            modified_files = []

            try:
                allowed_files = {
                    path.resolve()
                    for path in scan_repository(str(self.root))
                }

                # Validate every file before modifying any file
                for change in proposal.file_changes:

                    target = self._resolve_file(
                        change.file_path,
                        allowed_files
                    )

                    if target in backups:
                        raise ValueError("Duplicate target file.")

                    original_bytes = target.read_bytes()

                    current_hash = self._hash(original_bytes)

                    if current_hash != change.original_hash:
                        raise ValueError(
                            f"Stale proposal: {change.file_path}"
                        )

                    # Preserve exact original bytes for rollback
                    backups[target] = original_bytes

                    # Restrict the MVP to UTF-8 source files
                    if original_bytes.decode("utf-8") != (
                        change.original_content
                    ):
                        raise ValueError(
                            "Unsupported source encoding."
                        )

                    replacements[target] = (
                        change.proposed_content.encode("utf-8")
                    )

                # Apply all validated modifications
                for target, content in replacements.items():

                    # Recheck immediately before replacement
                    if target.read_bytes() != backups[target]:
                        raise ValueError(
                            f"File changed during execution: {target.name}"
                        )

                    self._atomic_write(target, content)

                    modified_files.append(target)

            except Exception as exc:

                rollback_failures = []

                # Restore previously modified files
                for target in reversed(modified_files):

                    try:
                        # Avoid overwriting a newer external edit
                        if target.read_bytes() != replacements[target]:
                            raise RuntimeError(
                                "File changed before rollback."
                            )

                        self._atomic_write(
                            target,
                            backups[target]
                        )

                    except Exception:
                        rollback_failures.append(str(target))

                self.store.mark_failed(proposal_id)

                if rollback_failures:
                    raise RuntimeError(
                        f"Rollback incomplete: {rollback_failures}"
                    ) from exc

                raise RuntimeError(
                    f"Proposal failed: {exc}. "
                    "Previously applied changes rolled back."
                ) from exc

            return self.store.mark_applied(proposal_id)