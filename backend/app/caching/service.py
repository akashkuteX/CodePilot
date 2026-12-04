import json
import os
from threading import Lock
from typing import Any

import redis
from dotenv import load_dotenv
from redis.backoff import NoBackoff
from redis.exceptions import RedisError
from redis.retry import Retry

from backend.app.caching.models import CacheStats

load_dotenv()


class CacheService:

    def __init__(self):

        self.enabled = (
            os.getenv("CACHE_ENABLED", "true").lower()
            == "true"
        )

        self.client = redis.Redis(
            host=os.getenv("REDIS_HOST", "127.0.0.1"),
            port=int(os.getenv("REDIS_PORT", "6379")),
            db=int(os.getenv("REDIS_DB", "0")),
            decode_responses=True,
            socket_connect_timeout=1,
            socket_timeout=1,
            retry=Retry(NoBackoff(), 0)
        )

        self._hits = 0
        self._misses = 0
        self._errors = 0

        self._lock = Lock()

    def get(self, key: str) -> Any:

        if not self.enabled:
            return None

        try:

            value = self.client.get(key)

            if value is None:

                with self._lock:
                    self._misses += 1

                return None

            result = json.loads(value)

            with self._lock:
                self._hits += 1

            return result

        except (RedisError, ValueError):

            with self._lock:
                self._errors += 1

            return None

    def set(
        self,
        key: str,
        value: Any,
        ttl: int = 300
    ) -> bool:

        if ttl <= 0:
            raise ValueError("TTL must be positive.")

        if not self.enabled:
            return False

        try:

            payload = json.dumps(value)

            self.client.set(
                key,
                payload,
                ex=ttl
            )

            return True

        except (RedisError, TypeError, ValueError):

            with self._lock:
                self._errors += 1

            return False

    def delete(self, key: str) -> bool:

        if not self.enabled:
            return False

        try:

            return bool(self.client.delete(key))

        except RedisError:

            with self._lock:
                self._errors += 1

            return False

    def stats(self) -> CacheStats:

        with self._lock:

            return CacheStats(
                hits=self._hits,
                misses=self._misses,
                errors=self._errors
            )

    def close(self) -> None:

        self.client.close()