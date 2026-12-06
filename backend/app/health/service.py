import os
from concurrent.futures import ThreadPoolExecutor

import httpx
from redis import Redis
from dotenv import load_dotenv

from backend.app.storage.database import get_connection

load_dotenv()


class HealthService:

    def check_postgres(self) -> bool:
        # Verify database connectivity
        with get_connection() as conn:
            with conn.cursor() as cursor:
                cursor.execute("SELECT 1")
                return cursor.fetchone()[0] == 1

    def check_redis(self, prefix: str, default_port: int) -> bool:
        # Use a short-lived Redis connection
        with Redis(
            host=os.getenv(f"{prefix}_HOST", "127.0.0.1"),
            port=int(os.getenv(f"{prefix}_PORT", default_port)),
            db=int(os.getenv(f"{prefix}_DB", "0")),
            socket_connect_timeout=1,
            socket_timeout=1
        ) as client:
            return bool(client.ping())

    def check_ollama(self) -> bool:
        # Check connectivity without running inference
        base_url = os.getenv(
            "OLLAMA_BASE_URL",
            "http://127.0.0.1:11434"
        ).rstrip("/")

        response = httpx.get(
            f"{base_url}/api/tags",
            timeout=2.0,
            trust_env=False
        )

        return response.status_code == 200

    def _safe_check(self, check) -> str:
        # Avoid exposing internal exception details
        try:
            return "healthy" if check() else "unhealthy"
        except Exception:
            return "unhealthy"

    def check_all(self) -> dict:
        checks = {
            "postgres": self.check_postgres,
            "redis": lambda: self.check_redis("REDIS", 6379),
            "queue_redis": lambda: self.check_redis(
                "QUEUE_REDIS", 6380
            ),
            "ollama": self.check_ollama
        }

        # Run independent checks concurrently
        with ThreadPoolExecutor(max_workers=4) as executor:
            futures = {
                name: executor.submit(self._safe_check, check)
                for name, check in checks.items()
            }

            dependencies = {
                name: future.result()
                for name, future in futures.items()
            }

        ready = all(
            status == "healthy"
            for status in dependencies.values()
        )

        return {
            "status": "ready" if ready else "not_ready",
            "dependencies": dependencies
        }