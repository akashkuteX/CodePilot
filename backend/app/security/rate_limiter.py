import os
from dataclasses import dataclass

from redis import Redis
from redis.exceptions import RedisError
from dotenv import load_dotenv

load_dotenv()


RATE_LIMIT_SCRIPT = """
local count = redis.call("INCR", KEYS[1])

if count == 1 or redis.call("TTL", KEYS[1]) < 0 then
    redis.call("EXPIRE", KEYS[1], ARGV[1])
end

local ttl = redis.call("TTL", KEYS[1])

return {count, ttl}
"""


@dataclass(frozen=True)
class RateLimitResult:
    allowed: bool
    limit: int
    remaining: int
    retry_after: int


class RateLimiter:

    def __init__(self):

        # Connect to the existing Redis cache instance
        self.client = Redis(
            host=os.getenv("REDIS_HOST", "127.0.0.1"),
            port=int(os.getenv("REDIS_PORT", "6379")),
            db=int(os.getenv("REDIS_DB", "0")),
            socket_connect_timeout=1,
            socket_timeout=1,
            decode_responses=True
        )

        # Register the atomic rate limiting script
        self.script = self.client.register_script(
            RATE_LIMIT_SCRIPT
        )

    def check(
        self,
        identifier: str,
        endpoint: str,
        limit: int,
        window: int = 60
    ) -> RateLimitResult:

        # Validate rate limiting configuration
        if limit <= 0 or window <= 0:
            raise ValueError(
                "Limit and window must be positive."
            )

        key = (
            f"codepilot:rate_limit:"
            f"{identifier}:{endpoint}"
        )

        try:

            # Increment counter and manage TTL atomically
            count, ttl = self.script(
                keys=[key],
                args=[window]
            )

        except RedisError as exc:
            raise RuntimeError(
                "Rate limiter unavailable."
            ) from exc

        return RateLimitResult(
            allowed=count <= limit,
            limit=limit,
            remaining=max(0, limit - count),
            retry_after=max(1, ttl)
        )

    def close(self):

        # Release Redis connections
        self.client.close()