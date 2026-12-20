"""Pure domain models, exceptions, and state-machine invariants for briefings and proposals."""

from __future__ import annotations

from dataclasses import dataclass
from enum import StrEnum
from typing import Final
import uuid

from contracts import BriefingInput, FeedbackRoute, ProjectScale


class _UnsetType:
    """Sentinel distinguishing an omitted override field from an explicit `None`."""

    def __repr__(self) -> str:
        return "UNSET"


UNSET: Final[_UnsetType] = _UnsetType()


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


class InvalidFeedbackError(BriefingDomainError):
    """Raised when a feedback submission is empty or semantically blank."""

    def __init__(self, message: str = "User feedback must not be empty.") -> None:
        super().__init__(message)


@dataclass(frozen=True, slots=True)
class BriefingForkOverrides:
    """Optional field overrides applied when forking an existing briefing."""

    topic: str | _UnsetType = UNSET
    practical_goal: str | _UnsetType = UNSET
    prior_knowledge: str | _UnsetType = UNSET
    stack_context: str | _UnsetType = UNSET
    project_scale: ProjectScale | _UnsetType = UNSET
    additional_notes: str | None | _UnsetType = UNSET


@dataclass(frozen=True, slots=True)
class ProposalRevisionPlan:
    """Validated state transition plan for persisting a feedback revision (`vN -> vN+1`)."""

    rejected_version_number: int
    next_version_number: int
    route_taken: FeedbackRoute
    next_status: ProposalStatus = ProposalStatus.DRAFT


def ensure_can_submit_feedback(
    *,
    briefing_id: uuid.UUID,
    briefing_status: BriefingStatus,
    proposal_status: ProposalStatus,
    user_feedback: str,
) -> str:
    """Valida se o briefing e a proposta aceitam novo feedback e retorna o texto normalizado.
    """
    if briefing_status == BriefingStatus.APPROVED:
        raise BriefingAlreadyApprovedError(briefing_id)
    if proposal_status != ProposalStatus.DRAFT:
        raise ProposalStateConflictError(
            "Somente proposta em DRAFT pode receber feedback"
        )
    normalized = user_feedback.strip()
    if normalized == "":
        raise InvalidFeedbackError()
    return normalized


def ensure_can_approve_proposal(
    *,
    briefing_id: uuid.UUID,
    briefing_status: BriefingStatus,
    proposal_status: ProposalStatus,
) -> None:
    """Valida se a proposta alvo pode ser aprovada para congelar o planejamento."""
    if briefing_status == BriefingStatus.APPROVED:
        raise BriefingAlreadyApprovedError(briefing_id)
    if proposal_status != ProposalStatus.DRAFT:
        raise ProposalStateConflictError(
            "Apenas propostas em DRAFT podem transitar para APPROVED."
        )


def plan_feedback_revision_transition(
    *,
    briefing_id: uuid.UUID,
    briefing_status: BriefingStatus,
    current_version_number: int,
    current_status: ProposalStatus,
    route_taken: FeedbackRoute,
) -> ProposalRevisionPlan:
    """Valida e calcula o plano de transição `vN (DRAFT -> REJECTED)` para `vN+1 (DRAFT)`."""
    if briefing_status == BriefingStatus.APPROVED:
        raise BriefingAlreadyApprovedError(briefing_id)
    if current_status != ProposalStatus.DRAFT or current_version_number < 1:
        raise ProposalStateConflictError("Apenas Propostas DRAFT podem ser revisadas.")
    return ProposalRevisionPlan(
        rejected_version_number=current_version_number,
        next_version_number=current_version_number + 1,
        route_taken=route_taken,
    )


def build_forked_briefing_input(
    source: BriefingInput,
    overrides: BriefingForkOverrides | None = None,
) -> BriefingInput:
    """Constrói um novo `BriefingInput` derivado de `source` sem modificar a origem."""
    if overrides is None:
        return source.model_copy()
    topic = overrides.topic if overrides.topic is not UNSET else source.topic
    practical_goal = (
        overrides.practical_goal
        if overrides.practical_goal is not UNSET
        else source.practical_goal
    )
    prior_knowledge = (
        overrides.prior_knowledge
        if overrides.prior_knowledge is not UNSET
        else source.prior_knowledge
    )
    stack_context = (
        overrides.stack_context
        if overrides.stack_context is not UNSET
        else source.stack_context
    )
    project_scale = (
        overrides.project_scale
        if overrides.project_scale is not UNSET
        else source.project_scale
    )
    additional_notes = (
        overrides.additional_notes
        if overrides.additional_notes is not UNSET
        else source.additional_notes
    )
    return BriefingInput(
        topic=topic,
        practical_goal=practical_goal,
        prior_knowledge=prior_knowledge,
        stack_context=stack_context,
        project_scale=project_scale,
        additional_notes=additional_notes,
    )
