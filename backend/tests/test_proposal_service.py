import hashlib

import pytest

from backend.app.editing.models import (
    RequestedFileChange,
    ProposalStatus
)

from backend.app.editing.proposal_service import ProposalService


@pytest.fixture
def setup(tmp_path):

    file = tmp_path / "calculator.py"
    file.write_bytes(b"a = 1\n")

    service = ProposalService(str(tmp_path))

    return service, file


def test_create_proposal(setup):

    service, file = setup

    proposal = service.create_proposal(
        "Update calculator.",
        [
            RequestedFileChange(
                file_path="calculator.py",
                proposed_content="a = 10\n"
            )
        ]
    )

    assert proposal.status == ProposalStatus.PENDING
    assert len(proposal.file_changes) == 1

    change = proposal.file_changes[0]

    assert change.original_content == "a = 1\n"
    assert change.proposed_content == "a = 10\n"
    assert change.original_hash == hashlib.sha256(
        b"a = 1\n"
    ).hexdigest()

    assert "+a = 10" in change.diff
    assert file.read_bytes() == b"a = 1\n"


def test_invalid_syntax(setup):

    service, _ = setup

    with pytest.raises(ValueError, match="syntax"):
        service.create_proposal(
            "Modify calculator.",
            [
                RequestedFileChange(
                    file_path="calculator.py",
                    proposed_content="def invalid("
                )
            ]
        )


def test_path_traversal(setup):

    service, _ = setup

    with pytest.raises(ValueError):
        service.create_proposal(
            "Modify external file.",
            [
                RequestedFileChange(
                    file_path="../external.py",
                    proposed_content="a = 10\n"
                )
            ]
        )


def test_duplicate_files(setup):

    service, _ = setup

    change = RequestedFileChange(
        file_path="calculator.py",
        proposed_content="a = 10\n"
    )

    with pytest.raises(ValueError, match="Duplicate"):
        service.create_proposal(
            "Modify calculator.",
            [change, change]
        )


def test_unchanged_content(setup):

    service, _ = setup

    with pytest.raises(ValueError, match="No changes"):
        service.create_proposal(
            "Modify calculator.",
            [
                RequestedFileChange(
                    file_path="calculator.py",
                    proposed_content="a = 1\n"
                )
            ]
        )


def test_empty_proposal(setup):

    service, _ = setup

    with pytest.raises(ValueError):
        service.create_proposal(
            "Modify calculator.",
            []
        )


def test_missing_file(setup):

    service, _ = setup

    with pytest.raises(ValueError):
        service.create_proposal(
            "Modify missing file.",
            [
                RequestedFileChange(
                    file_path="missing.py",
                    proposed_content="a = 10\n"
                )
            ]
        )


def test_empty_replacement(setup):

    service, _ = setup

    with pytest.raises(ValueError):
        service.create_proposal(
            "Remove calculator contents.",
            [
                RequestedFileChange(
                    file_path="calculator.py",
                    proposed_content=""
                )
            ]
        )