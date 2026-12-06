import os
import secrets

from dotenv import load_dotenv
from fastapi import HTTPException, Security
from fastapi.security import APIKeyHeader

load_dotenv()

api_key_header = APIKeyHeader(
    name="X-API-Key",
    auto_error=False
)


def get_configured_api_key() -> str:
    # Reject missing or weak configuration
    api_key = os.getenv("CODEPILOT_API_KEY", "").strip()

    if len(api_key) < 32:
        raise RuntimeError(
            "CODEPILOT_API_KEY must contain at least 32 characters."
        )

    return api_key


def verify_api_key(
    api_key: str | None = Security(api_key_header)
) -> None:
    # Load the configured credential
    expected_key = get_configured_api_key()

    # Compare credentials using constant-time comparison
    if not api_key or not secrets.compare_digest(
        api_key.encode("utf-8"),
        expected_key.encode("utf-8")
    ):
        raise HTTPException(
            status_code=401,
            detail="Invalid or missing API key.",
            headers={"WWW-Authenticate": "APIKey"}
        )
    