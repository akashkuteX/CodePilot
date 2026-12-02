from unittest.mock import Mock

import pytest

from backend.app.agent.tools import RepositoryTools


@pytest.fixture
def tools(tmp_path):
    (tmp_path / "calculator.py").write_text(
        "def add(a, b):\n"
        "    return a + b\n",
        encoding="utf-8"
    )

    (tmp_path / "main.py").write_text(
        "from calculator import add\n"
        "print(add(2, 3))\n",
        encoding="utf-8"
    )

    (tmp_path / ".env").write_text(
        "PASSWORD=test-secret",
        encoding="utf-8"
    )

    search_engine = Mock()

    return RepositoryTools(
        str(tmp_path),
        search_engine
    )


def test_read_file(tools):
    result = tools.read_file("calculator.py")

    assert "def add" in result["content"]
    assert result["truncated"] is False


def test_list_files(tools):
    result = tools.list_files()

    assert "calculator.py" in result["files"]
    assert "main.py" in result["files"]
    assert ".env" not in result["files"]


def test_find_references(tools):
    result = tools.find_references("add")

    assert len(result["references"]) == 3


def test_path_traversal(tools):
    with pytest.raises(ValueError):
        tools.read_file("../private.py")


def test_secret_file_blocked(tools):
    with pytest.raises(ValueError):
        tools.read_file(".env")


def test_absolute_path_blocked(tools):
    path = tools.root / "calculator.py"

    with pytest.raises(ValueError):
        tools.read_file(str(path))


def test_missing_file(tools):
    with pytest.raises(ValueError):
        tools.read_file("missing.py")


def test_file_truncation(tools):
    tools.MAX_FILE_CHARS = 10

    result = tools.read_file("calculator.py")

    assert len(result["content"]) == 10
    assert result["truncated"] is True


def test_search_code(tools):
    result = Mock()
    result.chunk.file_path = "calculator.py"
    result.chunk.symbol_name = "add"
    result.chunk.start_line = 1
    result.chunk.end_line = 2
    result.chunk.code = "def add(a, b): return a + b"
    result.score = 0.85

    tools.search_engine.search.return_value = [result]

    results = tools.search_code("addition", 3)

    assert len(results) == 1
    assert results[0]["symbol"] == "add"
    assert results[0]["score"] == 0.85

    tools.search_engine.search.assert_called_once_with(
        "addition", 3
    )


def test_registered_tools(tools):
    registry = tools.build_registry()

    names = {
        schema["function"]["name"]
        for schema in registry.get_schemas()
    }

    assert names == {
        "search_code",
        "read_file",
        "list_files",
        "find_references"
    }