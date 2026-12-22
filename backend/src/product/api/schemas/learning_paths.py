"""Pydantic request and response schemas for learning path and item progress REST endpoints."""

from __future__ import annotations

from datetime import datetime
import uuid

from pydantic import BaseModel, ConfigDict, field_validator, model_validator

from contracts import HttpUrlStr, ItemType, ResourceKind
from product.domain.learning_paths import (
    UNSET,
    ItemProgressOverrides,
    ItemProgressStatus,
    LearningPathStatus,
    SectionLockStatus,
)


class UpdateItemProgressRequest(BaseModel):
    """Payload parcial estrito para atualização do progresso de execução de um item.

    Qualquer campo estrutural da trilha (`title`, `conceptual_bridge`, `instructions`,
    `criteria`, `resources`, `order_index`, etc.) é rejeitado com `422` por `extra="forbid"`.
    """

    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    status: ItemProgressStatus | None = None
    notes: str | None = None
    deliverable_url: HttpUrlStr | None = None

    @field_validator("notes", "deliverable_url", mode="before")
    @classmethod
    def _blank_string_to_none(cls, value: object) -> object:
        if isinstance(value, str) and value.strip() == "":
            return None
        return value

    @model_validator(mode="after")
    def _validate_non_empty_patch_and_non_null_status(
        self,
    ) -> UpdateItemProgressRequest:
        if not self.model_fields_set:
            raise ValueError(
                "At least one field ('status', 'notes', or 'deliverable_url') must be provided."
            )
        if "status" in self.model_fields_set and self.status is None:
            raise ValueError("Field 'status' cannot be null.")
        return self

    def to_domain_overrides(self) -> ItemProgressOverrides:
        """Traduz apenas os campos enviados no JSON, preservando `UNSET` para omitidos."""
        fields_set = self.model_fields_set
        return ItemProgressOverrides(
            status=(
                self.status
                if "status" in fields_set and self.status is not None
                else UNSET
            ),
            notes=self.notes if "notes" in fields_set else UNSET,
            deliverable_url=(
                self.deliverable_url if "deliverable_url" in fields_set else UNSET
            ),
        )


class ItemResourceResponse(BaseModel):
    """Recurso `INGESTED_SOURCE` ou `CURATED_REFERENCE` ancorado a um item `STUDY`."""

    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    order_index: int
    source_kind: ResourceKind
    title: str
    url: str | None
    provider: str | None
    recommended_scope: str | None
    relevance_note: str


class ItemProgressResponse(BaseModel):
    """Estado mutável de execução de um item dentro da seção."""

    model_config = ConfigDict(from_attributes=True)

    status: ItemProgressStatus
    notes: str | None
    deliverable_url: str | None
    completed_at: datetime | None
    updated_at: datetime


class SectionItemResponse(BaseModel):
    """Item ordenado (`STUDY | ACTIVITY | MILESTONE`) retornado apenas em seções `UNLOCKED`."""

    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    order_index: int
    item_type: ItemType
    title: str
    conceptual_bridge: str | None
    instructions: str | None
    deliverable_description: str | None
    criteria: list[str] | None
    resources: list[ItemResourceResponse]
    progress: ItemProgressResponse


class PathSectionResponse(BaseModel):
    """Seção ordenada da trilha; quando `LOCKED`, `items` é sempre `[]`."""

    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    order_index: int
    title: str
    summary: str
    lock_status: SectionLockStatus
    total_items: int
    completed_items: int
    items: list[SectionItemResponse]


class LearningPathSummaryResponse(BaseModel):
    """Resumo de trilha sintetizada para listagens do usuário."""

    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    briefing_id: uuid.UUID
    proposal_version_id: uuid.UUID
    title: str
    project_specification: str
    status: LearningPathStatus
    total_sections: int
    unlocked_sections: int
    total_items: int
    completed_items: int
    completed_at: datetime | None
    archived_at: datetime | None
    created_at: datetime
    updated_at: datetime


class LearningPathDetailResponse(BaseModel):
    """Representação completa de uma trilha com gating sequencial de seções."""

    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    briefing_id: uuid.UUID
    proposal_version_id: uuid.UUID
    title: str
    project_specification: str
    status: LearningPathStatus
    total_items: int
    completed_items: int
    completed_at: datetime | None
    archived_at: datetime | None
    created_at: datetime
    updated_at: datetime
    sections: list[PathSectionResponse]
