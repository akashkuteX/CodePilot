from backend.app.indexing.merkle_tree import MerkleTree


def test_deterministic_root():

    first = MerkleTree({"a.py": "a", "b.py": "b"})
    second = MerkleTree({"b.py": "b", "a.py": "a"})

    assert first.root_hash == second.root_hash


def test_modified_content():

    first = MerkleTree({"a.py": "a"})
    second = MerkleTree({"a.py": "modified"})

    assert first.root_hash != second.root_hash


def test_file_rename():

    first = MerkleTree({"a.py": "a"})
    second = MerkleTree({"b.py": "a"})

    assert first.root_hash != second.root_hash


def test_empty_tree():

    tree = MerkleTree({})

    assert len(tree.root_hash) == 64
    assert tree.levels == []


def test_odd_number_of_leaves():

    tree = MerkleTree({
        "a.py": "a",
        "b.py": "b",
        "c.py": "c"
    })

    assert len(tree.levels[0]) == 3
    assert len(tree.levels[1]) == 2
    assert len(tree.levels[2]) == 1


def test_deleted_file():

    first = MerkleTree({"a.py": "a", "b.py": "b"})
    second = MerkleTree({"a.py": "a"})

    assert first.root_hash != second.root_hash