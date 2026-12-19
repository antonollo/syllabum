"""Base models, enums, and shared validators for Syllabum boundary contracts."""

from __future__ import annotations

from collections.abc import Sequence
from enum import StrEnum
from typing import Annotated, Protocol
from urllib.parse import urlsplit

from pydantic import AfterValidator, BaseModel, ConfigDict, Field


class ProjectScale(StrEnum):
    """Target size and depth of the practical project requested in a briefing."""

    SMALL = "SMALL"
    MEDIUM = "MEDIUM"
    LARGE = "LARGE"


class ItemType(StrEnum):
    """Ordered unit types inside a section (proposal syllabus and learning path)."""

    STUDY = "STUDY"
    ACTIVITY = "ACTIVITY"
    MILESTONE = "MILESTONE"


class FeedbackRoute(StrEnum):
    """Revision execution path chosen when iterating on a proposal draft."""

    LOCAL = "LOCAL"
    TARGETED = "TARGETED"
    DEEP_RESEARCH = "DEEP_RESEARCH"


class ResourceKind(StrEnum):
    """Distinguishes open RAG-eligible sources from closed/paid curated references."""

    INGESTED_SOURCE = "INGESTED_SOURCE"
    CURATED_REFERENCE = "CURATED_REFERENCE"


def _validate_http_url(value: str) -> str:
    parsed = urlsplit(value)
    if parsed.scheme not in {"http", "https"} or not parsed.netloc:
        raise ValueError("URL must be a valid http:// or https:// address.")
    return value


NonEmptyStr = Annotated[str, Field(min_length=1)]
HttpUrlStr = Annotated[str, Field(min_length=1), AfterValidator(_validate_http_url)]


class HasOrderIndex(Protocol):
    """Structural type for ordered contract items validated sequentially."""

    @property
    def order_index(self) -> int: ...


def validate_sequential_order_index(items: Sequence[HasOrderIndex], label: str) -> None:
    """Ensure ordered collections start at 1 and increment strictly without gaps."""
    expected = list(range(1, len(items) + 1))
    actual = [item.order_index for item in items]
    if actual != expected:
        raise ValueError(
            f"{label} must have sequential order_index values {expected}, got {actual}."
        )


class ContractModel(BaseModel):
    """Strict, immutable Pydantic base for all Product <-> AI Engine boundary contracts."""

    model_config = ConfigDict(
        extra="forbid",
        frozen=True,
        str_strip_whitespace=True,
    )
