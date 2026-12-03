from pathlib import Path
from tempfile import TemporaryDirectory

from backend.app.editing.models import RequestedFileChange
from backend.app.editing.proposal_service import ProposalService


with TemporaryDirectory() as directory:

    file = Path(directory) / "calculator.py"

    original = """def divide(a, b):
    return a / b
"""

    proposed = """def divide(a, b):
    if b == 0:
        raise ValueError("Cannot divide by zero")
    return a / b
"""

    file.write_text(original, encoding="utf-8")

    service = ProposalService(directory)

    proposal = service.create_proposal(
        user_query="Handle division by zero.",
        requested_changes=[
            RequestedFileChange(
                file_path="calculator.py",
                proposed_content=proposed
            )
        ]
    )

    print("Proposal ID:", proposal.proposal_id)
    print("Status:", proposal.status.value)
    print("Created at:", proposal.created_at)
    print("Files:", len(proposal.file_changes))

    for change in proposal.file_changes:
        print("\nFile:", change.file_path)
        print("Original hash:", change.original_hash)
        print("\nOriginal code:\n", change.original_content)
        print("\nProposed code:\n", change.proposed_content)
        print("\nGenerated diff:\n")
        print(change.diff)

    print(
        "\nOriginal file unchanged:",
        file.read_text(encoding="utf-8") == original
    )