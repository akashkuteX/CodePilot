from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
from uuid import uuid4

import pytest

from backend.app.editing.models import (
    ChangeProposal,
    ProposalStatus
)

from backend.app.editing.proposal_store import ProposalStore


@pytest.fixture
def setup():
    store = ProposalStore()

    proposal = ChangeProposal(
        proposal_id=str(uuid4()),
        user_query="Modify calculator",
        created_at=datetime.now(timezone.utc),
        status=ProposalStatus.PENDING,
        file_changes=()
    )

    store.add(proposal)

    return store, proposal.proposal_id


def test_approve(setup):
    store, pid = setup

    assert store.approve(pid).status == ProposalStatus.APPROVED


def test_reject(setup):
    store, pid = setup

    assert store.reject(pid).status == ProposalStatus.REJECTED


def test_unapproved_execution(setup):
    store, pid = setup

    with pytest.raises(ValueError):
        store.begin_apply(pid)


def test_rejected_execution(setup):
    store, pid = setup

    store.reject(pid)

    with pytest.raises(ValueError):
        store.begin_apply(pid)


def test_successful_lifecycle(setup):
    store, pid = setup

    store.approve(pid)
    store.begin_apply(pid)
    store.mark_applied(pid)

    assert store.get(pid).status == ProposalStatus.APPLIED


def test_failed_lifecycle(setup):
    store, pid = setup

    store.approve(pid)
    store.begin_apply(pid)
    store.mark_failed(pid)

    assert store.get(pid).status == ProposalStatus.FAILED


def test_duplicate_execution(setup):
    store, pid = setup

    store.approve(pid)
    store.begin_apply(pid)

    with pytest.raises(ValueError):
        store.begin_apply(pid)


def test_unknown_proposal(setup):
    store, _ = setup

    with pytest.raises(ValueError):
        store.get("unknown")


def test_concurrent_execution(setup):
    store, pid = setup

    store.approve(pid)

    def attempt():
        try:
            store.begin_apply(pid)
            return True
        except ValueError:
            return False

    with ThreadPoolExecutor(max_workers=10) as executor:
        results = list(
            executor.map(lambda _: attempt(), range(10))
        )

    assert results.count(True) == 1
    assert results.count(False) == 9


def test_original_snapshot_unchanged(setup):
    store, pid = setup

    original = store.get(pid)

    store.approve(pid)

    assert original.status == ProposalStatus.PENDING
    assert store.get(pid).status == ProposalStatus.APPROVED