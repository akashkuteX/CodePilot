import os
from typing import Callable

from redis import Redis
from rq import Queue, Retry
from rq.exceptions import NoSuchJobError
from rq.job import Job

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

        self.max_retries = int(
            os.getenv("INDEX_JOB_MAX_RETRIES", "2")
        )

        # Validate retry configuration
        if self.max_retries < 0:
            raise ValueError("Retry count cannot be negative.")

        # Initialize the indexing queue
        self.queue = Queue(
            name=os.getenv("INDEX_QUEUE_NAME", "indexing"),
            connection=self.connection,
            default_timeout=self.job_timeout,
        )

    def enqueue(self, function: Callable, *args, **kwargs) -> Job:

        # Configure bounded retries
        retry = (
            Retry(max=self.max_retries)
            if self.max_retries > 0
            else None
        )

        # Submit a background job
        return self.queue.enqueue_call(
            func=function,
            args=args,
            kwargs=kwargs,
            timeout=self.job_timeout,
            result_ttl=self.result_ttl,
            failure_ttl=86400,
            retry=retry,
        )

    def count(self) -> int:

        # Return the number of waiting jobs
        return self.queue.count

    def get_job(self, job_id: str) -> Job | None:

        # Retrieve a job from Redis
        try:
            job = Job.fetch(
                job_id,
                connection=self.connection,
            )

            # Restrict access to the indexing queue
            if job.origin != self.queue.name:
                return None

            return job

        except NoSuchJobError:
            return None

    @staticmethod
    def get_status(job: Job) -> str:

        # Map RQ states to API states
        status = job.get_status(refresh=True).value

        mapping = {
            "started": "running",
            "finished": "completed",
        }

        return mapping.get(status, status)

    def get_job_details(self, job_id: str) -> dict | None:

        # Retrieve job information
        job = self.get_job(job_id)

        if job is None:
            return None

        status = self.get_status(job)

        return {
            "job_id": job.id,
            "status": status,
            "created_at": job.created_at,
            "started_at": job.started_at,
            "ended_at": job.ended_at,
            "retries_left": job.retries_left or 0,
            "result": (
                job.return_value()
                if status == "completed"
                else None
            ),
            "error": (
                "Indexing job failed."
                if status == "failed"
                else None
            ),
        }

    def close(self) -> None:

        # Release Redis connections
        self.connection.close()