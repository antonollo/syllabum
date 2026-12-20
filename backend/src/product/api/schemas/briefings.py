"""Pydantic request and response schemas for briefing and proposal REST endpoints."""

from __future__ import annotations

from datetime import datetime
import uuid

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

from contracts import (
    BriefingInput,
    ExplicitExclusion,
    FeedbackRoute,
    MappedSource,
    NonEmptyStr,
    PlannedSection,
    ProjectScale,
)
from product.api.schemas.jobs import JobRunResponse
from product.domain.briefings import (
    UNSET,
    BriefingForkOverrides,
    BriefingStatus,
    ProposalStatus,
)


class CreateBriefingRequest(BaseModel):
    """Payload de entrada para criação de um briefing estruturado."""

    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    topic: str = Field(min_length=1, max_length=200)
    practical_goal: NonEmptyStr
    prior_knowledge: NonEmptyStr
    stack_context: NonEmptyStr
    project_scale: ProjectScale
    additional_notes: str | None = None

    @field_validator("additional_notes", mode="after")
    @classmethod
    def _empty_notes_to_none(cls, value: str | None) -> str | None:
        if value == "":
            return None
        return value

    def to_contract_input(self) -> BriefingInput:
        """Converte o payload HTTP no contrato imutável `BriefingInput`."""
        return BriefingInput(
            topic=self.topic,
            practical_goal=self.practical_goal,
            prior_knowledge=self.prior_knowledge,
            stack_context=self.stack_context,
            project_scale=self.project_scale,
            additional_notes=self.additional_notes,
        )


class ForkBriefingRequest(BaseModel):
    """Overrides parciais opcionais para derivar (*fork*) um briefing existente."""

    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    topic: str | None = Field(default=None, min_length=1, max_length=200)
    practical_goal: NonEmptyStr | None = None
    prior_knowledge: NonEmptyStr | None = None
    stack_context: NonEmptyStr | None = None
    project_scale: ProjectScale | None = None
    additional_notes: str | None = None

    @field_validator("additional_notes", mode="after")
    @classmethod
    def _empty_notes_to_none(cls, value: str | None) -> str | None:
        if value == "":
            return None
        return value

    @model_validator(mode="after")
    def _reject_explicit_null_on_required_fields(self) -> ForkBriefingRequest:
        non_nullable = (
            "topic",
            "practical_goal",
            "prior_knowledge",
            "stack_context",
            "project_scale",
        )
        for field_name in non_nullable:
            if field_name in self.model_fields_set and getattr(self, field_name) is None:
                raise ValueError(f"Field '{field_name}' cannot be null.")
        return self

    def to_domain_overrides(self) -> BriefingForkOverrides:
        """Traduz apenas os campos enviados no JSON, preservando `UNSET` para omitidos."""
        fields_set = self.model_fields_set
        return BriefingForkOverrides(
            topic=self.topic if "topic" in fields_set and self.topic is not None else UNSET,
            practical_goal=(
                self.practical_goal
                if "practical_goal" in fields_set and self.practical_goal is not None
                else UNSET
            ),
            prior_knowledge=(
                self.prior_knowledge
                if "prior_knowledge" in fields_set and self.prior_knowledge is not None
                else UNSET
            ),
            stack_context=(
                self.stack_context
                if "stack_context" in fields_set and self.stack_context is not None
                else UNSET
            ),
            project_scale=(
                self.project_scale
                if "project_scale" in fields_set and self.project_scale is not None
                else UNSET
            ),
            additional_notes=(
                self.additional_notes if "additional_notes" in fields_set else UNSET
            ),
        )


class SubmitFeedbackRequest(BaseModel):
    """Payload de feedback enviado pelo usuário sobre uma proposta `DRAFT`."""

    model_config = ConfigDict(extra="forbid")

    user_feedback: str


class BriefingResponse(BaseModel):
    """Representação serializada de um `Briefing`."""

    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    parent_briefing_id: uuid.UUID | None
    topic: str
    practical_goal: str
    prior_knowledge: str
    stack_context: str
    project_scale: ProjectScale
    additional_notes: str | None
    status: BriefingStatus
    approved_at: datetime | None
    created_at: datetime
    updated_at: datetime


class ProposalVersionResponse(BaseModel):
    """Representação serializada de uma versão `v1..vN` de proposta de escopo."""

    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    briefing_id: uuid.UUID
    version_number: int
    status: ProposalStatus
    route_taken: FeedbackRoute | None
    route_rationale: str | None
    rejection_feedback: str | None
    project_summary: str
    sections: list[PlannedSection]
    mapped_sources: list[MappedSource]
    explicit_exclusions: list[ExplicitExclusion]
    created_at: datetime
    approved_at: datetime | None
    rejected_at: datetime | None


class BriefingWithJobResponse(BaseModel):
    """Envelope `202 Accepted` para criação ou *fork* de briefing com job enfileirado."""

    briefing: BriefingResponse
    job: JobRunResponse


class JobAcceptedResponse(BaseModel):
    """Envelope `202 Accepted` para ações assíncronas que enfileiram um job."""

    job: JobRunResponse


class ApproveProposalResponse(BaseModel):
    """Envelope `202 Accepted` para aprovação de proposta e disparo de síntese."""

    briefing: BriefingResponse
    proposal: ProposalVersionResponse
    job: JobRunResponse
