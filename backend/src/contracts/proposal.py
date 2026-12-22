"""Proposal syllabus and feedback revision contracts."""

from __future__ import annotations

from pydantic import Field, model_validator

from contracts.base import (
    ContractModel,
    FeedbackRoute,
    HttpUrlStr,
    ItemType,
    NonEmptyStr,
    ResourceKind,
    validate_sequential_order_index,
)


class PlannedItem(ContractModel):
    """Lightweight planned syllabus item inside a draft proposal section."""

    order_index: int = Field(ge=1)
    item_type: ItemType
    title: NonEmptyStr
    objective: NonEmptyStr


class PlannedSection(ContractModel):
    """Ordered syllabus section containing typed planned items."""

    order_index: int = Field(ge=1)
    title: NonEmptyStr
    summary: NonEmptyStr
    planned_items: tuple[PlannedItem, ...] = Field(min_length=1)

    @model_validator(mode="after")
    def _check_planned_items_order(self) -> PlannedSection:
        validate_sequential_order_index(self.planned_items, "planned_items")
        return self


class MappedSource(ContractModel):
    """Source identified during research and linked to a proposal draft."""

    title: NonEmptyStr
    source_kind: ResourceKind
    rationale: NonEmptyStr
    url: HttpUrlStr | None = None


class ExplicitExclusion(ContractModel):
    """Topic deliberately excluded from scope to keep the path focused."""

    topic: NonEmptyStr
    reason: NonEmptyStr


class ProposalPayload(ContractModel):
    """Complete reviewable syllabus draft produced before human approval."""

    project_summary: NonEmptyStr
    sections: tuple[PlannedSection, ...] = Field(min_length=1)
    mapped_sources: tuple[MappedSource, ...] = Field(min_length=1)
    explicit_exclusions: tuple[ExplicitExclusion, ...] = Field(min_length=1)

    @model_validator(mode="after")
    def _check_sections_order(self) -> ProposalPayload:
        validate_sequential_order_index(self.sections, "sections")
        return self


class FeedbackInput(ContractModel):
    """User revision request referencing the rejected draft proposal."""

    previous_proposal: ProposalPayload
    user_feedback: NonEmptyStr
    previous_version_number: int = Field(ge=1)


class FeedbackRevisionOutput(ContractModel):
    """Engine output for a feedback iteration, including the selected route."""

    route_taken: FeedbackRoute
    route_rationale: NonEmptyStr
    proposal: ProposalPayload
