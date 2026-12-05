import os

from rq import Queue, SimpleWorker
from rq.timeouts import TimerDeathPenalty

from backend.app.jobs.connection import get_queue_connection


class WindowsWorker(SimpleWorker):

    death_penalty_class = TimerDeathPenalty


def main() -> None:

    connection = get_queue_connection()

    try:
        # Verify Redis connectivity
        connection.ping()

        # Subscribe to the indexing queue
        queue = Queue(
            name=os.getenv("INDEX_QUEUE_NAME", "indexing"),
            connection=connection,
        )

        # Initialize the Windows-compatible worker
        worker = WindowsWorker(
            [queue],
            connection=connection,
        )

        print(f"Listening to queue: {queue.name}")

        # Process jobs continuously
        worker.work()

    finally:
        connection.close()


if __name__ == "__main__":
    main()