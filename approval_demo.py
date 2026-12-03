from pathlib import Path
from tempfile import TemporaryDirectory

from backend.app.editing.models import RequestedFileChange
from backend.app.editing.proposal_service import ProposalService
from backend.app.editing.proposal_store import ProposalStore


with TemporaryDirectory() as directory:

    file = Path(directory) / "calculator.py"

    file.write_text("a = 1\n", encoding="utf-8")

    service = ProposalService(directory)
    store = ProposalStore()

    proposal = service.create_proposal(
        user_query="Change a to 10.",
        requested_changes=[
            RequestedFileChange(
                file_path="calculator.py",
                proposed_content="a = 10\n"
            )
        ]
    )

    store.add(proposal)

    proposal_id = proposal.proposal_id

    print("Initial:", store.get(proposal_id).status.value)

    # Attempt execution without approval
    try:
        store.begin_apply(proposal_id)
    except ValueError as exc:
        print("Unauthorized execution blocked:", exc)

    # Simulate explicit human approval
    store.approve(proposal_id)

    print("After approval:", store.get(proposal_id).status.value)

    store.begin_apply(proposal_id)

    print("Execution started:", store.get(proposal_id).status.value)

    # Attempt duplicate execution
    try:
        store.begin_apply(proposal_id)
    except ValueError as exc:
        print("Duplicate execution blocked:", exc)

    # Simulate successful execution
    store.mark_applied(proposal_id)

    print("Final status:", store.get(proposal_id).status.value)

    print("File unchanged:", file.read_text() == "a = 1\n")