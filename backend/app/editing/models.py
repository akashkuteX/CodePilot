from dataclasses import dataclass
from datetime import datetime
from enum import Enum

from pydantic import BaseModel, ConfigDict, Field


# Define valid proposal lifecycle states
class ProposalStatus(str, Enum):
    PENDING = "pending"
    APPROVED = "approved"
    REJECTED = "rejected"
    APPLYING = "applying"
    APPLIED = "applied"
    FAILED = "failed"


# Validate changes requested by the LLM
class RequestedFileChange(BaseModel):
    model_config = ConfigDict(
        extra="forbid",
        strict=True,
        frozen=True
    )

    file_path: str = Field(
        min_length=1,
        max_length=500
    )

    proposed_content: str = Field(
        max_length=6000
    )


# Store an immutable file modification
@dataclass(frozen=True)
class FileChange:
    file_path: str
    original_content: str
    proposed_content: str
    original_hash: str
    diff: str


# Store an immutable proposal snapshot
@dataclass(frozen=True)
class ChangeProposal:
    proposal_id: str
    user_query: str
    created_at: datetime
    status: ProposalStatus
    file_changes: tuple[FileChange, ...]