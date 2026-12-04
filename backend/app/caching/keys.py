import hashlib
import json
from typing import Any


def generate_cache_key(
    namespace: str,
    **components: Any
) -> str:

    # Serialize components deterministically
    payload = json.dumps(
        components,
        sort_keys=True,
        separators=(",", ":"),
        ensure_ascii=False
    )

    # Generate a stable fingerprint
    digest = hashlib.sha256(
        payload.encode("utf-8")
    ).hexdigest()

    return f"codepilot:v1:{namespace}:{digest}"