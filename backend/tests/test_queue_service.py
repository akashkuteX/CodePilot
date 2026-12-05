from unittest.mock import MagicMock, patch
from datetime import datetime, timezone

import pytest
from rq import Retry
from rq.exceptions import NoSuchJobError
from rq.job import JobStatus

from backend.app.jobs.queue_service import QueueService


@pytest.fixture
def service(monkeypatch):

    monkeypatch.setenv("INDEX_QUEUE_NAME", "indexing")
    monkeypatch.setenv("INDEX_JOB_TIMEOUT", "600")
    monkeypatch.setenv("INDEX_JOB_RESULT_TTL", "3600")
    monkeypatch.setenv("INDEX_JOB_MAX_RETRIES", "2")

    connection = MagicMock()

    with patch(
        "backend.app.jobs.queue_service.Queue"
    ) as queue_class:

        queue_class.return_value.name = "indexing"

        yield QueueService(connection=connection)


def test_queue_initialization(service):

    assert service.queue.name == "indexing"
    assert service.job_timeout == 600
    assert service.result_ttl == 3600
    assert service.max_retries == 2


def test_enqueue_job(service):

    job = MagicMock()
    service.queue.enqueue_call.return_value = job

    result = service.enqueue(sum, [10, 20, 30])

    assert result is job

    arguments = service.queue.enqueue_call.call_args.kwargs

    assert arguments["func"] is sum
    assert arguments["args"] == ([10, 20, 30],)
    assert arguments["timeout"] == 600
    assert arguments["result_ttl"] == 3600
    assert arguments["failure_ttl"] == 86400


def test_enqueue_retry_configuration(service):

    service.enqueue(sum, [10, 20])

    arguments = service.queue.enqueue_call.call_args.kwargs

    assert isinstance(arguments["retry"], Retry)
    assert arguments["retry"].max == 2


def test_enqueue_without_retries(service):

    service.max_retries = 0

    service.enqueue(sum, [10, 20])

    arguments = service.queue.enqueue_call.call_args.kwargs

    assert arguments["retry"] is None


def test_negative_retry_configuration(monkeypatch):

    monkeypatch.setenv("INDEX_JOB_MAX_RETRIES", "-1")

    with pytest.raises(ValueError):
        QueueService(connection=MagicMock())


def test_queue_count(service):

    service.queue.count = 5

    assert service.count() == 5


def test_get_existing_job(service):

    job = MagicMock()
    job.origin = "indexing"

    with patch(
        "backend.app.jobs.queue_service.Job.fetch",
        return_value=job,
    ):

        assert service.get_job("job-123") is job


def test_get_missing_job(service):

    with patch(
        "backend.app.jobs.queue_service.Job.fetch",
        side_effect=NoSuchJobError,
    ):

        assert service.get_job("missing") is None


def test_reject_job_from_other_queue(service):

    job = MagicMock()
    job.origin = "another-queue"

    with patch(
        "backend.app.jobs.queue_service.Job.fetch",
        return_value=job,
    ):

        assert service.get_job("job-123") is None


@pytest.mark.parametrize(
    "rq_status, expected",
    [
        (JobStatus.QUEUED, "queued"),
        (JobStatus.STARTED, "running"),
        (JobStatus.FINISHED, "completed"),
        (JobStatus.FAILED, "failed"),
        (JobStatus.SCHEDULED, "scheduled"),
        (JobStatus.DEFERRED, "deferred"),
        (JobStatus.STOPPED, "stopped"),
        (JobStatus.CANCELED, "canceled"),
    ],
)
def test_status_mapping(service, rq_status, expected):

    job = MagicMock()
    job.get_status.return_value = rq_status

    assert service.get_status(job) == expected


def test_completed_job_details(service):

    job = MagicMock()

    job.id = "job-123"
    job.created_at = datetime.now(timezone.utc)
    job.started_at = job.created_at
    job.ended_at = job.created_at
    job.retries_left = 2

    job.get_status.return_value = JobStatus.FINISHED
    job.return_value.return_value = {
        "generated_embeddings": 10
    }

    with patch.object(service, "get_job", return_value=job):

        details = service.get_job_details("job-123")

    assert details["status"] == "completed"
    assert details["result"]["generated_embeddings"] == 10
    assert details["retries_left"] == 2
    assert details["error"] is None


def test_failed_job_details(service):

    job = MagicMock()

    job.id = "job-123"
    job.retries_left = 0
    job.get_status.return_value = JobStatus.FAILED
    job.exc_info = "Sensitive internal exception"

    with patch.object(service, "get_job", return_value=job):

        details = service.get_job_details("job-123")

    assert details["status"] == "failed"
    assert details["result"] is None
    assert details["retries_left"] == 0
    assert details["error"] == "Indexing job failed."
    assert "exc_info" not in details

    job.return_value.assert_not_called()


def test_running_job_details(service):

    job = MagicMock()

    job.id = "job-123"
    job.retries_left = 2
    job.get_status.return_value = JobStatus.STARTED

    with patch.object(service, "get_job", return_value=job):

        details = service.get_job_details("job-123")

    assert details["status"] == "running"
    assert details["result"] is None
    assert details["error"] is None

    job.return_value.assert_not_called()


def test_missing_job_details(service):

    with patch.object(service, "get_job", return_value=None):

        assert service.get_job_details("missing") is None


def test_close_connection(service):

    service.close()

    service.connection.close.assert_called_once()