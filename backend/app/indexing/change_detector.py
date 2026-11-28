from dataclasses import dataclass

from .merkle_tree import MerkleTree


@dataclass
class ChangeSet:

    added: list[str]
    modified: list[str]
    deleted: list[str]
    unchanged: list[str]


def detect_changes(
    previous: MerkleTree,
    current: MerkleTree
) -> ChangeSet:

    # Skip individual hash comparisons if roots match
    if previous.root_hash == current.root_hash:

        return ChangeSet(
            added=[],
            modified=[],
            deleted=[],
            unchanged=list(current.file_hashes)
        )

    old_paths = set(previous.file_hashes)
    new_paths = set(current.file_hashes)

    added = new_paths - old_paths
    deleted = old_paths - new_paths

    modified = []
    unchanged = []

    # Compare files present in both snapshots
    for path in sorted(old_paths & new_paths):

        if previous.file_hashes[path] != current.file_hashes[path]:
            modified.append(path)
        else:
            unchanged.append(path)

    return ChangeSet(
        added=sorted(added),
        modified=modified,
        deleted=sorted(deleted),
        unchanged=unchanged
    )