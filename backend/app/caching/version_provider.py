from pathlib import Path

from backend.app.storage.snapshot_repository import (
    SnapshotRepository
)


class RepositoryVersionProvider:

    def __init__(
        self,
        repo_path: str,
        snapshot_repository: SnapshotRepository
    ):

        self.repo_path = str(Path(repo_path).resolve())
        self.snapshot_repository = snapshot_repository

    def get_version(self) -> str | None:

        # Retrieve the last successfully indexed version
        return self.snapshot_repository.get_root_hash(
            self.repo_path
        )