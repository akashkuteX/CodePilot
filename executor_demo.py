from pathlib import Path
from tempfile import TemporaryDirectory

from backend.app.editing.models import RequestedFileChange
from backend.app.editing.proposal_service import ProposalService
from backend.app.editing.proposal_store import ProposalStore
from backend.app.editing.executor import ProposalExecutor


with TemporaryDirectory() as directory:

    root = Path(directory)

    calculator = root / "calculator.py"
    config = root / "config.py"

    calculator.write_bytes(b"a = 1\n")
    config.write_bytes(b"LIMIT = 100\n")

    service = ProposalService(directory)
    store = ProposalStore()
    executor = ProposalExecutor(directory, store)

    proposal = service.create_proposal(
        user_query="Update calculator and configuration.",
        requested_changes=[
            RequestedFileChange(
                file_path="calculator.py",
                proposed_content="a = 10\n"
            ),
            RequestedFileChange(
                file_path="config.py",
                proposed_content="LIMIT = 200\n"
            )
        ]
    )

    store.add(proposal)

    # Display changes for human review
    for change in proposal.file_changes:
        print(change.diff)

    print("Status:", proposal.status.value)

    # Require explicit human approval
    decision = input("Approve changes? (yes/no): ")

    if decision.strip().lower() == "yes":

        store.approve(proposal.proposal_id)

        result = executor.apply(proposal.proposal_id)

        print("Final status:", result.status.value)

    else:
        store.reject(proposal.proposal_id)
        print("Proposal rejected.")

    print("Calculator:", calculator.read_text().strip())
    print("Config:", config.read_text().strip())