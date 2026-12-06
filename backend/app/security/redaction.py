import re


REDACTION_MARKER = "[REDACTED]"

SECRET_ASSIGNMENT_PATTERN = re.compile(
    r"""(?im)(\b(?:[\w]*_)?(?:api_?key|password|passwd|"""
    r"""secret|token|access_?key|private_?key)\b"""
    r"""\s*(?::[^=\r\n]+)?=\s*)"""
    r"""(["'])([^\r\n]*?)\2"""
)

SECRET_PATTERNS = (
    # AWS access key identifiers
    re.compile(r"\b(?:AKIA|ASIA)[A-Z0-9]{16}\b"),

    # GitHub access tokens
    re.compile(r"\bgh[pousr]_[A-Za-z0-9]{20,}\b"),

    # GitHub fine-grained tokens
    re.compile(r"\bgithub_pat_[A-Za-z0-9_]{20,}\b"),

    # OpenAI-style API keys
    re.compile(r"\bsk-[A-Za-z0-9_-]{20,}\b"),

    # Bearer credentials
    re.compile(
        r"(?i)(?<=Bearer )[A-Za-z0-9._~+/-]{8,}=*"
    ),
)


def redact_secrets(content: str) -> str:

    # Redact sensitive variable assignments
    sanitized = SECRET_ASSIGNMENT_PATTERN.sub(
        lambda match: (
            f"{match.group(1)}"
            f"{match.group(2)}"
            f"{REDACTION_MARKER}"
            f"{match.group(2)}"
        ),
        content
    )

    # Redact recognizable credential formats
    for pattern in SECRET_PATTERNS:
        sanitized = pattern.sub(
            REDACTION_MARKER,
            sanitized
        )

    return sanitized