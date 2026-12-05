import os

from dotenv import load_dotenv
from redis import Redis

load_dotenv()


def get_queue_connection() -> Redis:

    # Create a dedicated queue connection
    return Redis(
        host=os.getenv("QUEUE_REDIS_HOST", "127.0.0.1"),
        port=int(os.getenv("QUEUE_REDIS_PORT", "6380")),
        db=int(os.getenv("QUEUE_REDIS_DB", "0")),
        socket_connect_timeout=2,
        decode_responses=False,
    )