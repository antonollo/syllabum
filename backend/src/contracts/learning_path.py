"""Synthesized Contextual Bridge learning path contracts."""

from __future__ import annotations

from typing import Annotated, Literal

from pydantic import Field, model_validator

from contracts.base import (
    ContractModel,
    HttpUrlStr,
    ItemType,
    NonEmptyStr,
    ResourceKind,
    validate_sequential_order_index,
)


class IngestedSourceResource(ContractModel):
    """Open documentation, RFC, or repository eligible for RAG grounding in Phase 2."""

    source_kind: Literal[ResourceKind.INGESTED_SOURCE] = ResourceKind.INGESTED_SOURCE
    title: NonEmptyStr
    url: HttpUrlStr
    relevance_note: NonEmptyStr


class CuratedReferenceResource(ContractModel):
    """Closed/paid course or book referenced with a surgical scope cut."""

    source_kind: Literal[ResourceKind.CURATED_REFERENCE] = (
        ResourceKind.CURATED_REFERENCE
    )
    title: NonEmptyStr
    provider: NonEmptyStr
    recommended_scope: NonEmptyStr
    relevance_note: NonEmptyStr
    url: HttpUrlStr | None = None


ItemResource = Annotated[
    IngestedSourceResource | CuratedReferenceResource,
    Field(discriminator="source_kind"),
]


class StudyItem(ContractModel):
    """Contextual Bridge unit pairing a concise conceptual bridge with curated resources."""

    order_index: int = Field(ge=1)
    item_type: Literal[ItemType.STUDY] = ItemType.STUDY
    title: NonEmptyStr
    conceptual_bridge: NonEmptyStr
    resources: tuple[ItemResource, ...] = Field(min_length=1)


class ActivityItem(ContractModel):
    """Guided hands-on exercise with objective verification checklist."""

    order_index: int = Field(ge=1)
    item_type: Literal[ItemType.ACTIVITY] = ItemType.ACTIVITY
    title: NonEmptyStr
    instructions: NonEmptyStr
    verification_criteria: tuple[NonEmptyStr, ...] = Field(min_length=1)


class MilestoneItem(ContractModel):
    """Practical project deliverable milestone with clear acceptance criteria."""

    order_index: int = Field(ge=1)
    item_type: Literal[ItemType.MILESTONE] = ItemType.MILESTONE
    title: NonEmptyStr
    deliverable_description: NonEmptyStr
    acceptance_criteria: tuple[NonEmptyStr, ...] = Field(min_length=1)


SynthesizedSectionItem = Annotated[
    StudyItem | ActivityItem | MilestoneItem,
    Field(discriminator="item_type"),
]


class SynthesizedSection(ContractModel):
    """Frozen learning path section containing interleaved typed items."""

    order_index: int = Field(ge=1)
    title: NonEmptyStr
    summary: NonEmptyStr
    items: tuple[SynthesizedSectionItem, ...] = Field(min_length=1)

    @model_validator(mode="after")
    def _check_items_order(self) -> SynthesizedSection:
        validate_sequential_order_index(self.items, "items")
        return self


class SynthesizedLearningPath(ContractModel):
    """Frozen Contextual Bridge learning path synthesized after proposal approval."""

    title: NonEmptyStr
    project_specification: NonEmptyStr
    sections: tuple[SynthesizedSection, ...] = Field(min_length=1)

    @model_validator(mode="after")
    def _check_sections_order(self) -> SynthesizedLearningPath:
        validate_sequential_order_index(self.sections, "sections")
        return self
