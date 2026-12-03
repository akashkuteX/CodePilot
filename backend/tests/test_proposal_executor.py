from unittest.mock import patch

import pytest

from backend.app.editing.models import (
    RequestedFileChange,
    ProposalStatus
)

from backend.app.editing.proposal_service import ProposalService
from backend.app.editing.proposal_store import ProposalStore
from backend.app.editing.executor import ProposalExecutor


@pytest.fixture
def setup(tmp_path):

    first = tmp_path / "first.py"
    second = tmp_path / "second.py"

    first.write_bytes(b"a = 1\n")
    second.write_bytes(b"b = 2\n")

    service = ProposalService(str(tmp_path))
    store = ProposalStore()
    executor = ProposalExecutor(str(tmp_path), store)

    proposal = service.create_proposal(
        user_query="Modify both files.",
        requested_changes=[
            RequestedFileChange(
                file_path="first.py",
                proposed_content="a = 10\n"
            ),
            RequestedFileChange(
                file_path="second.py",
                proposed_content="b = 20\n"
            )
        ]
    )

    store.add(proposal)

    return executor, store, proposal, first, second


def test_successful_execution(setup):

    executor, store, proposal, first, second = setup

    store.approve(proposal.proposal_id)

    result = executor.apply(proposal.proposal_id)

    assert result.status == ProposalStatus.APPLIED
    assert first.read_bytes() == b"a = 10\n"
    assert second.read_bytes() == b"b = 20\n"


def test_unapproved_execution(setup):

    executor, store, proposal, first, second = setup

    with pytest.raises(ValueError):
        executor.apply(proposal.proposal_id)

    assert first.read_bytes() == b"a = 1\n"
    assert second.read_bytes() == b"b = 2\n"


def test_rejected_proposal(setup):

    executor, store, proposal, first, second = setup

    store.reject(proposal.proposal_id)

    with pytest.raises(ValueError):
        executor.apply(proposal.proposal_id)

    assert first.read_bytes() == b"a = 1\n"
    assert second.read_bytes() == b"b = 2\n"


def test_stale_proposal(setup):

    executor, store, proposal, first, second = setup

    store.approve(proposal.proposal_id)

    second.write_bytes(b"b = 999\n")

    with pytest.raises(RuntimeError, match="Stale proposal"):
        executor.apply(proposal.proposal_id)

    assert first.read_bytes() == b"a = 1\n"
    assert second.read_bytes() == b"b = 999\n"

    assert store.get(
        proposal.proposal_id
    ).status == ProposalStatus.FAILED


def test_duplicate_execution(setup):

    executor, store, proposal, first, second = setup

    store.approve(proposal.proposal_id)

    executor.apply(proposal.proposal_id)

    with patch.object(executor, "_atomic_write") as writer:

        result = executor.apply(proposal.proposal_id)

        writer.assert_not_called()

    assert result.status == ProposalStatus.APPLIED


def test_rollback_on_partial_failure(setup):

    executor, store, proposal, first, second = setup

    store.approve(proposal.proposal_id)

    original_write = executor._atomic_write

    def failing_write(target, content):

        if target == second:
            raise OSError("Simulated write failure")

        original_write(target, content)

    with patch.object(
        executor,
        "_atomic_write",
        side_effect=failing_write
    ):
        with pytest.raises(RuntimeError):
            executor.apply(proposal.proposal_id)

    assert first.read_bytes() == b"a = 1\n"
    assert second.read_bytes() == b"b = 2\n"

    assert store.get(
        proposal.proposal_id
    ).status == ProposalStatus.FAILED


def test_rollback_failure_reported(setup):

    executor, store, proposal, first, second = setup

    store.approve(proposal.proposal_id)

    original_write = executor._atomic_write

    def failing_write(target, content):

        if target == second or content == b"a = 1\n":
            raise OSError("Simulated failure")

        original_write(target, content)

    with patch.object(
        executor,
        "_atomic_write",
        side_effect=failing_write
    ):
        with pytest.raises(
            RuntimeError,
            match="Rollback incomplete"
        ):
            executor.apply(proposal.proposal_id)

    assert store.get(
        proposal.proposal_id
    ).status == ProposalStatus.FAILED