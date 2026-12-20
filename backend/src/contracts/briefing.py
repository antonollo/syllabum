"""Briefing input contract submitted by Product to the Learning Engine."""

from __future__ import annotations

from pydantic import field_validator

from contracts.base import ContractModel, NonEmptyStr, ProjectScale


class BriefingInput(ContractModel):
    """Structured learning intent capturing goal, prior knowledge, stack, and scale."""

    topic: NonEmptyStr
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
