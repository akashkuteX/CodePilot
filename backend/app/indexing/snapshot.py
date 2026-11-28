import hashlib
from pathlib import Path

from .scanner import scan_repository
from .merkle_tree import MerkleTree


def hash_file(file_path: Path) -> str:

    hasher = hashlib.sha256()

    # Read files in blocks to limit memory usage
    with file_path.open("rb") as file:

        while block := file.read(8192):
            hasher.update(block)

    return hasher.hexdigest()


def create_snapshot(repo_path: str) -> MerkleTree:

    root = Path(repo_path).resolve()

    files = scan_repository(repo_path)

    file_hashes = {}

    # Map relative file paths to content hashes
    for file_path in files:

        relative_path = file_path.relative_to(root).as_posix()

        file_hashes[relative_path] = hash_file(file_path)

    return MerkleTree(file_hashes)