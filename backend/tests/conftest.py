import pytest

from backend.app.indexing.models import CodeChunk
from backend.app.retrieval.models import SearchResult
from fastapi.testclient import TestClient
from unittest.mock import MagicMock

from backend.app.security.rate_limiter import RateLimitResult


TEST_API_KEY = "codepilot-test-key-not-for-production-123456"
@pytest.fixture
def make_result():

    def factory(
        chunk_id="chunk-1",
        file_path="calculator.py",
        symbol_name="add",
        start_line=1,
        end_line=2,
        code="def add(a, b):\n    return a + b",
        score=0.85
    ):

        # Construct a reusable search result
        chunk = CodeChunk(
            chunk_id=chunk_id,
            file_path=file_path,
            symbol_name=symbol_name,
            chunk_type="function",
            start_line=start_line,
            end_line=end_line,
            code=code,
            content_hash="test-hash"
        )

        return SearchResult(
            chunk=chunk,
            score=score
        )

    return factory

@pytest.fixture(autouse=True)
def configure_test_authentication(monkeypatch):
    # Configure the test credential
    monkeypatch.setenv("CODEPILOT_API_KEY", TEST_API_KEY)

    # Preserve the original constructor
    original_init = TestClient.__init__

    def authenticated_init(self, *args, **kwargs):
        original_init(self, *args, **kwargs)

        # Attach the test credential
        self.headers.setdefault("X-API-Key", TEST_API_KEY)

    monkeypatch.setattr(
        TestClient,
        "__init__",
        authenticated_init
    )

@pytest.fixture(autouse=True)
def mock_rate_limiter(monkeypatch):
    from backend.app.main import app

    limiter = MagicMock()

    # Allow requests by default in existing API tests
    limiter.check.side_effect = (
        lambda identifier, endpoint, limit, window=60:
        RateLimitResult(
            allowed=True,
            limit=limit,
            remaining=limit - 1,
            retry_after=60
        )
    )

    # Inject the mocked rate limiter
    monkeypatch.setattr(
        app.state,
        "rate_limiter",
        limiter,
        raising=False
    )

    return limiter