import re
import tokenize
from pathlib import Path

from pydantic import BaseModel, ConfigDict, Field

from backend.app.indexing.scanner import scan_repository
from backend.app.retrieval.persistent_search import PersistentSearchEngine
from backend.app.security.policy import is_sensitive_path
from backend.app.security.redaction import redact_secrets

from .models import Tool
from .registry import ToolRegistry


class ToolArguments(BaseModel):
    model_config = ConfigDict(
        extra="forbid",
        strict=True
    )


class SearchCodeArguments(ToolArguments):
    query: str = Field(min_length=1, max_length=1000)
    top_k: int = Field(default=3, ge=1, le=5)


class ReadFileArguments(ToolArguments):
    file_path: str = Field(min_length=1, max_length=500)


class ListFilesArguments(ToolArguments):
    pass


class FindReferencesArguments(ToolArguments):
    symbol: str = Field(min_length=1, max_length=100)


class RepositoryTools:

    MAX_FILE_CHARS = 6000
    MAX_FILE_SIZE = 1_000_000
    MAX_FILES = 100
    MAX_REFERENCES = 20

    def __init__(
        self,
        repo_path: str,
        search_engine: PersistentSearchEngine
    ):
        self.root = Path(repo_path).resolve()
        self.search_engine = search_engine

    # Discover allowed repository files
    def _allowed_files(self) -> list[Path]:
        files = []

        for path in scan_repository(str(self.root)):
            resolved = path.resolve()

            if not resolved.is_relative_to(self.root):
                continue

            relative_path = resolved.relative_to(self.root)

            # Exclude sensitive files
            if is_sensitive_path(relative_path):
                continue

            files.append(resolved)

        return files

    # Validate repository file access
    def _resolve_file(self, file_path: str) -> Path:
        requested = Path(file_path)

        if requested.is_absolute() or requested.drive:
            raise ValueError("Absolute paths are not allowed.")

        # Reject sensitive requested paths
        if is_sensitive_path(requested):
            raise ValueError("File is not allowed.")

        target = (self.root / requested).resolve()

        if not target.is_relative_to(self.root):
            raise ValueError("Path outside repository.")

        # Reject sensitive resolved paths
        if is_sensitive_path(target.relative_to(self.root)):
            raise ValueError("File is not allowed.")

        if target not in self._allowed_files():
            raise ValueError("File is not allowed.")

        return target

    # Search relevant code using embeddings
    def search_code(self, query: str, top_k: int = 3) -> list:

        sanitized_query = redact_secrets(query)

        results = self.search_engine.search(
            sanitized_query,
            top_k
        )

        allowed_paths = {
            path.relative_to(self.root).as_posix()
            for path in self._allowed_files()
        }

        return [
            {
                "file_path": result.chunk.file_path,
                "symbol": result.chunk.symbol_name,
                "start_line": result.chunk.start_line,
                "end_line": result.chunk.end_line,
                "code": redact_secrets(
                    result.chunk.code
                )[:2000],
                "score": round(result.score, 4)
            }
            for result in results
            if result.chunk.file_path in allowed_paths
        ]

    # Read a bounded amount of sanitized source code
    def read_file(self, file_path: str) -> dict:
        target = self._resolve_file(file_path)

        if target.stat().st_size > self.MAX_FILE_SIZE:
            raise ValueError("File exceeds size limit.")

        with tokenize.open(target) as file:
            content = file.read(self.MAX_FILE_SIZE + 1)

        if len(content) > self.MAX_FILE_SIZE:
            raise ValueError("File exceeds size limit.")

        # Redact before truncating source content
        sanitized = redact_secrets(content)

        return {
            "file_path": target.relative_to(
                self.root
            ).as_posix(),
            "content": sanitized[:self.MAX_FILE_CHARS],
            "truncated": len(sanitized) > self.MAX_FILE_CHARS
        }

    # List permitted repository source files
    def list_files(self) -> dict:
        files = self._allowed_files()

        return {
            "files": [
                path.relative_to(self.root).as_posix()
                for path in files[:self.MAX_FILES]
            ],
            "total_files": len(files),
            "truncated": len(files) > self.MAX_FILES
        }

    # Find textual references in sanitized source code
    def find_references(self, symbol: str) -> dict:
        pattern = re.compile(
            rf"\b{re.escape(symbol)}\b"
        )

        references = []

        for path in self._allowed_files():

            try:
                if path.stat().st_size > self.MAX_FILE_SIZE:
                    continue

                with tokenize.open(path) as file:
                    content = file.read(self.MAX_FILE_SIZE + 1)

                if len(content) > self.MAX_FILE_SIZE:
                    continue

                # Search only sanitized source content
                sanitized = redact_secrets(content)

                for line_number, line in enumerate(
                    sanitized.splitlines(), 1
                ):

                    if pattern.search(line):
                        references.append({
                            "file_path": path.relative_to(
                                self.root
                            ).as_posix(),
                            "line": line_number,
                            "code": line.strip()[:300]
                        })

                    if len(references) > self.MAX_REFERENCES:
                        return {
                            "references": references[
                                :self.MAX_REFERENCES
                            ],
                            "truncated": True
                        }

            except (OSError, UnicodeError, SyntaxError):
                continue

        return {
            "references": references,
            "truncated": False
        }

    # Register all repository tools
    def build_registry(self) -> ToolRegistry:
        registry = ToolRegistry()

        registry.register(Tool(
            name="search_code",
            description="Find relevant repository code using semantic or hybrid retrieval.",
            parameters=SearchCodeArguments,
            handler=self.search_code
        ))

        registry.register(Tool(
            name="read_file",
            description="Read the contents of a specific Python file. Use this tool when the user provides an exact file path.",
            parameters=ReadFileArguments,
            handler=self.read_file
        ))

        registry.register(Tool(
            name="list_files",
            description="List all available Python source files. Takes no arguments.",
            parameters=ListFilesArguments,
            handler=self.list_files
        ))

        registry.register(Tool(
            name="find_references",
            description="Find textual occurrences of a symbol across repository files. Use this to locate definitions, imports and usages.",
            parameters=FindReferencesArguments,
            handler=self.find_references
        ))

        return registry