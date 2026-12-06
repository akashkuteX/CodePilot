from pathlib import Path


REDACTION_POLICY_VERSION = "1"

SENSITIVE_DIRECTORIES = frozenset({
    ".ssh",
    ".aws",
    ".azure",
    ".gnupg",
    ".secrets",
    "secrets",
    "credentials"
})

SENSITIVE_FILENAMES = frozenset({
    ".env",
    ".env.local",
    ".env.production",
    "credentials.json",
    "secrets.json",
    "credentials.py",
    "secrets.py",
    "private_key.py",
    "id_rsa",
    "id_ed25519"
})

SENSITIVE_EXTENSIONS = frozenset({
    ".pem",
    ".key",
    ".p12",
    ".pfx",
    ".kdbx"
})


def is_sensitive_path(path: Path) -> bool:
    # Normalize path components for case-insensitive matching
    parts = [part.lower() for part in path.parts]
    filename = path.name.lower()

    # Reject sensitive directories
    if any(part in SENSITIVE_DIRECTORIES for part in parts[:-1]):
        return True

    # Reject known credential files
    if filename in SENSITIVE_FILENAMES:
        return True

    # Reject environment configuration variants
    if filename.startswith(".env."):
        return True

    # Reject private key and credential formats
    if path.suffix.lower() in SENSITIVE_EXTENSIONS:
        return True

    return False