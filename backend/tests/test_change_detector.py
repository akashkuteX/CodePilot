from backend.app.indexing.merkle_tree import MerkleTree
from backend.app.indexing.change_detector import detect_changes


def test_unchanged_repository():

    previous = MerkleTree({"a.py": "a"})
    current = MerkleTree({"a.py": "a"})

    changes = detect_changes(previous, current)

    assert changes.added == []
    assert changes.modified == []
    assert changes.deleted == []
    assert changes.unchanged == ["a.py"]


def test_added_file():

    previous = MerkleTree({})
    current = MerkleTree({"a.py": "a"})

    changes = detect_changes(previous, current)

    assert changes.added == ["a.py"]


def test_modified_file():

    previous = MerkleTree({"a.py": "a"})
    current = MerkleTree({"a.py": "modified"})

    changes = detect_changes(previous, current)

    assert changes.modified == ["a.py"]


def test_deleted_file():

    previous = MerkleTree({"a.py": "a"})
    current = MerkleTree({})

    changes = detect_changes(previous, current)

    assert changes.deleted == ["a.py"]


def test_mixed_changes():

    previous = MerkleTree({
        "a.py": "a",
        "b.py": "b",
        "c.py": "c"
    })

    current = MerkleTree({
        "a.py": "a",
        "b.py": "modified",
        "d.py": "d"
    })

    changes = detect_changes(previous, current)

    assert changes.added == ["d.py"]
    assert changes.modified == ["b.py"]
    assert changes.deleted == ["c.py"]
    assert changes.unchanged == ["a.py"]