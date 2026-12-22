"""SQLAlchemy ORM model for durable background job tracking (`job_runs`)."""

from __future__ import annotations

from datetime import datetime
import uuid

from sqlalchemy import CheckConstraint, DateTime, ForeignKey, Index, String, Text, func
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column

from product.domain.jobs import JobStatus, JobTargetType, JobType
from product.infrastructure.db.base import Base

_JOB_STATUS_VALUES = ", ".join(f"'{s.value}'" for s in JobStatus)
_JOB_TYPE_VALUES = ", ".join(f"'{t.value}'" for t in JobType)
_JOB_TARGET_TYPE_VALUES = ", ".join(f"'{t.value}'" for t in JobTargetType)


class JobRun(Base):
    """Registro durável de execução de jobs assíncronos no PostgreSQL."""

    __tablename__ = "job_runs"
    __table_args__ = (
        CheckConstraint(f"status IN ({_JOB_STATUS_VALUES})", name="status"),
        CheckConstraint(f"job_type IN ({_JOB_TYPE_VALUES})", name="job_type"),
        CheckConstraint(
            f"target_type IN ({_JOB_TARGET_TYPE_VALUES})",
            name="target_type",
        ),
        Index("ix_job_runs_target_status", "target_type", "target_id", "status"),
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
    job_type: Mapped[str] = mapped_column(String(40), nullable=False)
    target_type: Mapped[str] = mapped_column(String(40), nullable=False)
    target_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), nullable=False)
    status: Mapped[str] = mapped_column(
        String(20),
        nullable=False,
        default=JobStatus.QUEUED.value,
    )
    current_step: Mapped[str | None] = mapped_column(String(160), nullable=True)
    result_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), nullable=True
    )
    error_message: Mapped[str | None] = mapped_column(Text, nullable=True)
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
    started_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    finished_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
