"""Pure domain enums and exceptions for Contextual Bridge learning paths."""

from __future__ import annotations

from enum import StrEnum
import uuid


class LearningPathStatus(StrEnum):
    """Operational lifecycle states of a synthesized learning path."""

    ACTIVE = "ACTIVE"
    COMPLETED = "COMPLETED"
    ARCHIVED = "ARCHIVED"


class ItemProgressStatus(StrEnum):
    """Mutable execution progress states for an individual section item."""

    TODO = "TODO"
    IN_PROGRESS = "IN_PROGRESS"
    DONE = "DONE"


class SectionLockStatus(StrEnum):
    """Derived sequential availability state of a learning path section."""

    UNLOCKED = "UNLOCKED"
    LOCKED = "LOCKED"


class LearningPathDomainError(Exception):
    """Base error for learning path domain rule failures."""


class LearningPathNotFoundError(LearningPathDomainError):
    """Raised when a learning path does not exist or is not owned by the caller."""

    def __init__(self, learning_path_id: uuid.UUID) -> None:
        self.learning_path_id = learning_path_id
        super().__init__(f"Learning path '{learning_path_id}' was not found.")


class LearningPathAlreadyExistsError(LearningPathDomainError):
    """Raised when a briefing or approved proposal already has a synthesized path."""

    def __init__(
        self,
        *,
        briefing_id: uuid.UUID | None = None,
        proposal_version_id: uuid.UUID | None = None,
    ) -> None:
        self.briefing_id = briefing_id
        self.proposal_version_id = proposal_version_id
        super().__init__(
            "A synthesized learning path already exists for briefing "
            f"'{briefing_id}' / proposal '{proposal_version_id}'."
        )


class LearningPathSynthesisStateError(LearningPathDomainError):
    """Raised when attempting to synthesize a path from non-approved planning state."""

    def __init__(self, message: str) -> None:
        super().__init__(message)


class SectionItemNotFoundError(LearningPathDomainError):
    """Raised when a section item does not exist inside the target learning path."""

    def __init__(
        self,
        *,
        learning_path_id: uuid.UUID,
        section_item_id: uuid.UUID,
    ) -> None:
        self.learning_path_id = learning_path_id
        self.section_item_id = section_item_id
        super().__init__(
            f"Section item '{section_item_id}' was not found in learning path "
            f"'{learning_path_id}'."
        )
