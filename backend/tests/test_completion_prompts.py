from backend.app.completion.prompts import build_fim_prompt


def test_fim_prompt_structure():
    prefix = "def add(a, b):\n    "
    suffix = "\nprint(add(2, 3))"

    expected = (
        "<|fim_prefix|>"
        + prefix
        + "<|fim_suffix|>"
        + suffix
        + "<|fim_middle|>"
    )

    assert build_fim_prompt(prefix, suffix) == expected


def test_empty_suffix():
    result = build_fim_prompt("def add(a, b):", "")

    assert result == (
        "<|fim_prefix|>def add(a, b):"
        "<|fim_suffix|><|fim_middle|>"
    )


def test_preserve_whitespace():
    prefix = "def add(a, b):\n    "
    suffix = "\n\n"

    result = build_fim_prompt(prefix, suffix)

    assert result == (
        "<|fim_prefix|>"
        + prefix
        + "<|fim_suffix|>"
        + suffix
        + "<|fim_middle|>"
    )


def test_empty_context():
    assert build_fim_prompt("", "") == (
        "<|fim_prefix|>"
        "<|fim_suffix|>"
        "<|fim_middle|>"
    )