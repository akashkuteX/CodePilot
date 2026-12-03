import ast
import hashlib
import tokenize

from datetime import datetime, timezone
from pathlib import Path
from uuid import uuid4
from backend.app.editing.diff_service import DiffService

from backend.app.editing.models import (
    RequestedFileChange,
    FileChange,
    ChangeProposal,
    ProposalStatus
)

from backend.app.indexing.scanner import scan_repository


class ProposalService:

    MAX_FILES = 3
    MAX_FILE_CHARS = 6000
    MAX_FILE_BYTES = 24000

    def __init__(self, repo_path: str):
        self.root = Path(repo_path).resolve()

    # Validate repository file paths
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

    # Calculate SHA-256 from original file bytes
    @staticmethod
    def _calculate_hash(content: bytes) -> str:
        return hashlib.sha256(content).hexdigest()

    # Generate a deterministic diff
    

    # Validate Python syntax without executing code
    @staticmethod
    def _validate_syntax(content: str) -> None:
        try:
            ast.parse(content)
        except SyntaxError as exc:
            raise ValueError(
                "Proposed code contains invalid Python syntax."
            ) from exc

    # Create a validated change proposal
    def create_proposal(
        self,
        user_query: str,
        requested_changes: list[RequestedFileChange]
    ) -> ChangeProposal:

        if not user_query.strip():
            raise ValueError("User query cannot be empty.")

        if not 1 <= len(requested_changes) <= self.MAX_FILES:
            raise ValueError("Proposal must contain 1 to 3 files.")

        allowed_files = {
            path.resolve()
            for path in scan_repository(str(self.root))
        }

        file_changes = []
        seen_paths = set()

        for change in requested_changes:

            target = self._resolve_file(
                change.file_path,
                allowed_files
            )

            # Prevent duplicate modifications
            if target in seen_paths:
                raise ValueError("Duplicate file modification.")

            seen_paths.add(target)

            # Reject large files before reading
            if target.stat().st_size > self.MAX_FILE_BYTES:
                raise ValueError("File exceeds size limit.")

            original_bytes = target.read_bytes()

            if len(original_bytes) > self.MAX_FILE_BYTES:
                raise ValueError("File exceeds size limit.")

            # Detect Python source encoding
            from io import BytesIO

            encoding, _ = tokenize.detect_encoding(
                BytesIO(original_bytes).readline
            )

            original_content = original_bytes.decode(encoding)

            if len(original_content) > self.MAX_FILE_CHARS:
                raise ValueError("File exceeds content limit.")

            proposed_content = change.proposed_content

            if not proposed_content.strip():
                raise ValueError("Empty replacement is not allowed.")

            if original_content == proposed_content:
                raise ValueError("No changes detected.")

            self._validate_syntax(proposed_content)

            original_hash = self._calculate_hash(
                original_bytes
            )

            diff = DiffService.generate(
                    file_path=target.relative_to(self.root).as_posix(),
                    original_content=original_content,
                    proposed_content=proposed_content
                )

            file_changes.append(
                FileChange(
                    file_path=target.relative_to(
                        self.root
                    ).as_posix(),
                    original_content=original_content,
                    proposed_content=proposed_content,
                    original_hash=original_hash,
                    diff=diff
                )
            )

        return ChangeProposal(
            proposal_id=str(uuid4()),
            user_query=user_query,
            created_at=datetime.now(timezone.utc),
            status=ProposalStatus.PENDING,
            file_changes=tuple(file_changes)
        )