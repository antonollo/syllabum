"""SQLAlchemy ORM model for versioned scope proposals (`proposal_versions`)."""

from __future__ import annotations

from datetime import datetime
from typing import Any
import uuid

from sqlalchemy import (
    CheckConstraint,
    DateTime,
    ForeignKey,
    Index,
    Integer,
    String,
    Text,
    UniqueConstraint,
    func,
    text,
)
from sqlalchemy.dialects.postgresql import JSONB, UUID
from sqlalchemy.orm import Mapped, mapped_column

from contracts import FeedbackRoute, ProposalPayload
from product.domain.briefings import ProposalStatus
from product.infrastructure.db.base import Base

_PROPOSAL_STATUS_VALUES = ", ".join(f"'{s.value}'" for s in ProposalStatus)
_FEEDBACK_ROUTE_VALUES = ", ".join(f"'{r.value}'" for r in FeedbackRoute)


class ProposalVersion(Base):
    """Snapshot versionado (`v1..vN`) de uma proposta de escopo para um briefing."""

    __tablename__ = "proposal_versions"
    __table_args__ = (
        UniqueConstraint(
            "briefing_id",
            "version_number",
            name="uq_proposal_versions_briefing_version",
        ),
        CheckConstraint("version_number >= 1", name="version_number_positive"),
        CheckConstraint(f"status IN ({_PROPOSAL_STATUS_VALUES})", name="status"),
        CheckConstraint(
            f"route_taken IS NULL OR route_taken IN ({_FEEDBACK_ROUTE_VALUES})",
            name="route_taken",
        ),
        CheckConstraint(
            "(version_number = 1 AND route_taken IS NULL) "
            "OR (version_number > 1 AND route_taken IS NOT NULL)",
            name="route_matches_version",
        ),
        Index(
            "uq_proposal_versions_one_draft_per_briefing",
            "briefing_id",
            unique=True,
            postgresql_where=text("status = 'DRAFT'"),
        ),
        Index(
            "uq_proposal_versions_one_approved_per_briefing",
            "briefing_id",
            unique=True,
            postgresql_where=text("status = 'APPROVED'"),
        ),
    )

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        primary_key=True,
        default=uuid.uuid4,
    )
    briefing_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("briefings.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    version_number: Mapped[int] = mapped_column(Integer, nullable=False)
    status: Mapped[str] = mapped_column(
        String(20),
        nullable=False,
        default=ProposalStatus.DRAFT.value,
    )
    route_taken: Mapped[str | None] = mapped_column(String(20), nullable=True)
    route_rationale: Mapped[str | None] = mapped_column(Text, nullable=True)
    rejection_feedback: Mapped[str | None] = mapped_column(Text, nullable=True)
    project_summary: Mapped[str] = mapped_column(Text, nullable=False)
    sections: Mapped[list[dict[str, Any]]] = mapped_column(JSONB, nullable=False)
    mapped_sources: Mapped[list[dict[str, Any]]] = mapped_column(JSONB, nullable=False)
    explicit_exclusions: Mapped[list[dict[str, Any]]] = mapped_column(
        JSONB,
        nullable=False,
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=func.now(),
    )
    approved_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )
    rejected_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )

    def to_contract_payload(self) -> ProposalPayload:
        """Reconstrói e valida o snapshot JSONB como contrato `ProposalPayload`."""
        return ProposalPayload.model_validate(
            {
                "project_summary": self.project_summary,
                "sections": self.sections,
                "mapped_sources": self.mapped_sources,
                "explicit_exclusions": self.explicit_exclusions,
            }
        )
