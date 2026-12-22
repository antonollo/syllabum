"""SQLAlchemy ORM model for structured learning briefings (`briefings`)."""

from __future__ import annotations

from datetime import datetime
import uuid

from sqlalchemy import CheckConstraint, DateTime, ForeignKey, Index, String, Text, func
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column

from contracts import BriefingInput, ProjectScale
from product.domain.briefings import BriefingStatus
from product.infrastructure.db.base import Base

_BRIEFING_STATUS_VALUES = ", ".join(f"'{s.value}'" for s in BriefingStatus)
_PROJECT_SCALE_VALUES = ", ".join(f"'{s.value}'" for s in ProjectScale)


class Briefing(Base):
    """Briefing estruturado de aprendizagem (com suporte a derivação via *fork*)."""

    __tablename__ = "briefings"
    __table_args__ = (
        CheckConstraint(f"status IN ({_BRIEFING_STATUS_VALUES})", name="status"),
        CheckConstraint(
            f"project_scale IN ({_PROJECT_SCALE_VALUES})",
            name="project_scale",
        ),
        CheckConstraint(
            "parent_briefing_id IS NULL OR parent_briefing_id <> id",
            name="no_self_fork",
        ),
        Index("ix_briefings_user_created_at", "user_id", "created_at"),
    )

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        primary_key=True,
        default=uuid.uuid4,
    )
    user_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    parent_briefing_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("briefings.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    topic: Mapped[str] = mapped_column(String(200), nullable=False)
    practical_goal: Mapped[str] = mapped_column(Text, nullable=False)
    prior_knowledge: Mapped[str] = mapped_column(Text, nullable=False)
    stack_context: Mapped[str] = mapped_column(Text, nullable=False)
    project_scale: Mapped[str] = mapped_column(String(20), nullable=False)
    additional_notes: Mapped[str | None] = mapped_column(Text, nullable=True)
    status: Mapped[str] = mapped_column(
        String(20),
        nullable=False,
        default=BriefingStatus.PLANNING.value,
    )
    approved_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=func.now(),
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=func.now(),
        onupdate=func.now(),
    )

    def to_contract_input(self) -> BriefingInput:
        """Converte o briefing persistido para o contrato imutável `BriefingInput`."""
        return BriefingInput(
            topic=self.topic,
            practical_goal=self.practical_goal,
            prior_knowledge=self.prior_knowledge,
            stack_context=self.stack_context,
            project_scale=ProjectScale(self.project_scale),
            additional_notes=self.additional_notes,
        )
