import os
from typing import Callable

from rq import Queue
from rq.job import Job
from redis import Redis

from backend.app.jobs.connection import get_queue_connection


class QueueService:

    def __init__(self, connection: Redis | None = None):

        self.connection = (
            connection
            if connection is not None
            else get_queue_connection()
        )

        self.job_timeout = int(
            os.getenv("INDEX_JOB_TIMEOUT", "600")
        )

        self.result_ttl = int(
            os.getenv("INDEX_JOB_RESULT_TTL", "3600")
        )

        # Initialize the indexing queue
        self.queue = Queue(
            name=os.getenv("INDEX_QUEUE_NAME", "indexing"),
            connection=self.connection,
            default_timeout=self.job_timeout,
        )

    def enqueue(self, function: Callable, *args, **kwargs) -> Job:

        # Submit a background job
        return self.queue.enqueue_call(
            func=function,
            args=args,
            kwargs=kwargs,
            timeout=self.job_timeout,
            result_ttl=self.result_ttl,
            failure_ttl=86400,
        )

    def count(self) -> int:

        # Return the number of waiting jobs
        return self.queue.count

    def close(self) -> None:

        self.connection.close()