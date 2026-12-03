from dataclasses import replace
from threading import Lock

from backend.app.editing.models import (
    ChangeProposal,
    ProposalStatus
)


class ProposalStore:

    def __init__(self):
        self._proposals: dict[str, ChangeProposal] = {}
        self._lock = Lock()

    # Store a newly created proposal
    def add(self, proposal: ChangeProposal) -> None:
        with self._lock:

            if proposal.proposal_id in self._proposals:
                raise ValueError("Proposal already exists.")

            if proposal.status != ProposalStatus.PENDING:
                raise ValueError("New proposal must be pending.")

            self._proposals[proposal.proposal_id] = proposal

    # Retrieve an immutable proposal
    def get(self, proposal_id: str) -> ChangeProposal:
        with self._lock:

            if proposal_id not in self._proposals:
                raise ValueError("Proposal not found.")

            return self._proposals[proposal_id]

    # Validate and perform an atomic state transition
    def _transition(
        self,
        proposal_id: str,
        expected: ProposalStatus,
        target: ProposalStatus
    ) -> ChangeProposal:

        with self._lock:

            proposal = self._proposals.get(proposal_id)

            if proposal is None:
                raise ValueError("Proposal not found.")

            if proposal.status != expected:
                raise ValueError(
                    f"Cannot transition from "
                    f"{proposal.status.value} "
                    f"to {target.value}."
                )

            updated = replace(
                proposal,
                status=target
            )

            self._proposals[proposal_id] = updated

            return updated

    # Approve a pending proposal
    def approve(self, proposal_id: str) -> ChangeProposal:
        return self._transition(
            proposal_id,
            ProposalStatus.PENDING,
            ProposalStatus.APPROVED
        )

    # Reject a pending proposal
    def reject(self, proposal_id: str) -> ChangeProposal:
        return self._transition(
            proposal_id,
            ProposalStatus.PENDING,
            ProposalStatus.REJECTED
        )

    # Claim an approved proposal for execution
    def begin_apply(self, proposal_id: str) -> ChangeProposal:
        return self._transition(
            proposal_id,
            ProposalStatus.APPROVED,
            ProposalStatus.APPLYING
        )

    # Mark execution as successful
    def mark_applied(self, proposal_id: str) -> ChangeProposal:
        return self._transition(
            proposal_id,
            ProposalStatus.APPLYING,
            ProposalStatus.APPLIED
        )

    # Mark execution as failed
    def mark_failed(self, proposal_id: str) -> ChangeProposal:
        return self._transition(
            proposal_id,
            ProposalStatus.APPLYING,
            ProposalStatus.FAILED
        )