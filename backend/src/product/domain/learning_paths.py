"""Pure domain enums, value objects, exceptions, and invariants for Contextual Bridge learning paths."""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass
from enum import StrEnum
from typing import Final
import uuid

from contracts import ItemType


class _UnsetType:
    """Sentinel distinguishing an omitted patch field from an explicit `None`."""

    def __repr__(self) -> str:
        return "UNSET"


UNSET: Final[_UnsetType] = _UnsetType()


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


class LearningPathStateConflictError(LearningPathDomainError):
    """Raised when a mutation or lifecycle transition violates the current path status."""

    def __init__(self, message: str) -> None:
        super().__init__(message)


class SectionLockedError(LearningPathDomainError):
    """Raised when attempting to update item progress inside a `LOCKED` section."""

    def __init__(
        self,
        *,
        section_id: uuid.UUID | None = None,
        order_index: int | None = None,
    ) -> None:
        self.section_id = section_id
        self.order_index = order_index
        label = (
            f"order_index={order_index}" if order_index is not None else str(section_id)
        )
        super().__init__(
            f"Section ({label}) is locked until all items in preceding sections are DONE."
        )


class InvalidDeliverableError(LearningPathDomainError):
    """Raised when attaching a deliverable link to an item type that forbids it."""

    def __init__(self, item_type: ItemType) -> None:
        self.item_type = item_type
        super().__init__(
            f"Items of type '{item_type.value}' do not accept a deliverable_url."
        )


@dataclass(frozen=True, slots=True)
class ItemProgressOverrides:
    """Partial mutable execution fields submitted on a section item progress update."""

    status: ItemProgressStatus | _UnsetType = UNSET
    notes: str | None | _UnsetType = UNSET
    deliverable_url: str | None | _UnsetType = UNSET


@dataclass(frozen=True, slots=True)
class SectionProgressSnapshot:
    """Lightweight pure-domain projection of a section's order and item statuses."""

    section_id: uuid.UUID
    order_index: int
    item_statuses: tuple[ItemProgressStatus, ...]


def compute_section_lock_statuses(
    sections: Sequence[SectionProgressSnapshot],
) -> dict[uuid.UUID, SectionLockStatus]:
    """Deriva o estado sequencial (`UNLOCKED` | `LOCKED`) de cada seção da trilha."""
    if not sections:
        return {}
    sequential_state: dict[uuid.UUID, SectionLockStatus] = {}
    ordered_sections = sorted(sections, key=lambda section: section.order_index)
    unlocked_section = True
    for section in ordered_sections:
        if not unlocked_section:
            sequential_state[section.section_id] = SectionLockStatus.LOCKED
        else:
            sequential_state[section.section_id] = SectionLockStatus.UNLOCKED
        if not section.item_statuses or not all(
            status == ItemProgressStatus.DONE for status in section.item_statuses
        ):
            unlocked_section = False
    return sequential_state


def ensure_can_update_item_progress(
    *,
    path_status: LearningPathStatus,
    section_lock_status: SectionLockStatus,
    item_type: ItemType,
    deliverable_url: str | None,
) -> None:
    """Valida se um item pode receber atualização de progresso no estado atual."""
    if path_status != LearningPathStatus.ACTIVE:
        raise LearningPathStateConflictError(
            "Apenas Paths ativos podem aceitar modificações."
        )
    if section_lock_status == SectionLockStatus.LOCKED:
        raise SectionLockedError()
    if deliverable_url is not None and item_type == ItemType.STUDY:
        raise InvalidDeliverableError(item_type)


def compute_learning_path_status_after_progress(
    *,
    current_status: LearningPathStatus,
    sections: Sequence[SectionProgressSnapshot],
) -> LearningPathStatus:
    """Determina o `LearningPathStatus` resultante após atualizar o progresso de um item."""
    if current_status != LearningPathStatus.ACTIVE:
        raise LearningPathStateConflictError("Path não está ativo.")
    if not sections:
        return LearningPathStatus.ACTIVE
    for section in sections:
        if not section.item_statuses or not all(
            status == ItemProgressStatus.DONE for status in section.item_statuses
        ):
            return LearningPathStatus.ACTIVE
    return LearningPathStatus.COMPLETED


def ensure_can_archive_learning_path(
    *,
    current_status: LearningPathStatus,
) -> None:
    """Valida se a trilha pode transitar para `LearningPathStatus.ARCHIVED`."""
    if current_status != LearningPathStatus.ACTIVE:
        raise LearningPathStateConflictError(
            "O Path já foi concluído ou já está arquivado."
        )
