"""Pure domain enums and exceptions for briefings and versioned proposals."""

from __future__ import annotations

from enum import StrEnum
import uuid


class BriefingStatus(StrEnum):
    """Lifecycle states of a structured learning briefing."""

    PLANNING = "PLANNING"
    APPROVED = "APPROVED"


class ProposalStatus(StrEnum):
    """Lifecycle states of a versioned scope proposal (`v1..vN`)."""

    DRAFT = "DRAFT"
    REJECTED = "REJECTED"
    APPROVED = "APPROVED"


class BriefingDomainError(Exception):
    """Base error for briefing and proposal domain rule failures."""


class BriefingNotFoundError(BriefingDomainError):
    """Raised when a briefing does not exist or is not owned by the caller."""

    def __init__(self, briefing_id: uuid.UUID) -> None:
        self.briefing_id = briefing_id
        super().__init__(f"Briefing '{briefing_id}' was not found.")


class BriefingAlreadyApprovedError(BriefingDomainError):
    """Raised when attempting to modify or submit feedback on an approved briefing."""

    def __init__(self, briefing_id: uuid.UUID) -> None:
        self.briefing_id = briefing_id
        super().__init__(
            f"Briefing '{briefing_id}' is already approved and locked for planning changes."
        )


class ProposalNotFoundError(BriefingDomainError):
    """Raised when a proposal version does not exist for the target briefing."""

    def __init__(
        self,
        *,
        briefing_id: uuid.UUID,
        version_number: int | None = None,
        proposal_id: uuid.UUID | None = None,
    ) -> None:
        self.briefing_id = briefing_id
        self.version_number = version_number
        self.proposal_id = proposal_id
        if version_number is not None:
            detail = (
                f"Proposal version v{version_number} was not found for briefing "
                f"'{briefing_id}'."
            )
        elif proposal_id is not None:
            detail = (
                f"Proposal '{proposal_id}' was not found for briefing '{briefing_id}'."
            )
        else:
            detail = f"No matching proposal was found for briefing '{briefing_id}'."
        super().__init__(detail)


class ProposalStateConflictError(BriefingDomainError):
    """Raised when a proposal transition or uniqueness invariant is violated."""

    def __init__(self, message: str) -> None:
        super().__init__(message)
