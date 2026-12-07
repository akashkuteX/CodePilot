from pathlib import Path

from backend.app.security.policy import is_sensitive_path


SUPPORTED_EXTENSIONS = {".py"}

IGNORED_DIRECTORIES = {
    ".git",
    ".venv",
    "venv",
    "node_modules",
    "__pycache__",
    ".idea",
    ".vscode",
    "dist",
    "build"
}


def scan_repository(repo_path: str) -> list[Path]:
    root = Path(repo_path).resolve()
    files = []

    # Validate repository path
    if not root.is_dir():
        raise ValueError("Invalid repository path")

    # Traverse repository files
    for path in root.rglob("*"):

        relative_path = path.relative_to(root)

        # Exclude evaluation data from the searchable corpus
        if relative_path.as_posix().startswith("backend/app/evaluation/"):
            continue

        # Skip ignored directories and their contents
        if any(
            part in IGNORED_DIRECTORIES
            for part in relative_path.parts
        ):
            continue

        # Exclude sensitive files and directories
        if is_sensitive_path(relative_path):
            continue

        # Collect supported source files
        if path.is_file() and not path.is_symlink():
            if path.suffix in SUPPORTED_EXTENSIONS:
                files.append(path)

    return sorted(files)


if __name__ == "__main__":
    files = scan_repository(".")

    for file in files:
        print(file)

    print(f"\nTotal files: {len(files)}")