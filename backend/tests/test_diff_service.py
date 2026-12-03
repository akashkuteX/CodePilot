from backend.app.editing.diff_service import DiffService


def test_added_line():
    diff = DiffService.generate(
        "calculator.py",
        "a = 1\n",
        "a = 1\nb = 2\n"
    )

    assert "+b = 2" in diff


def test_removed_line():
    diff = DiffService.generate(
        "calculator.py",
        "a = 1\nb = 2\n",
        "a = 1\n"
    )

    assert "-b = 2" in diff


def test_modified_line():
    diff = DiffService.generate(
        "calculator.py",
        "a = 1\n",
        "a = 10\n"
    )

    assert "-a = 1\n" in diff
    assert "+a = 10\n" in diff


def test_identical_content():
    diff = DiffService.generate(
        "calculator.py",
        "a = 1\n",
        "a = 1\n"
    )

    assert diff == ""


def test_file_headers():
    diff = DiffService.generate(
        "calculator.py",
        "a = 1\n",
        "a = 2\n"
    )

    assert "--- a/calculator.py" in diff
    assert "+++ b/calculator.py" in diff


def test_missing_final_newline():
    diff = DiffService.generate(
        "calculator.py",
        "a = 1",
        "a = 1\n"
    )

    assert "\\ No newline at end of file" in diff