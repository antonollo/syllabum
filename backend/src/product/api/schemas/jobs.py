"""Pydantic response schemas for async job polling endpoints."""

from __future__ import annotations

from datetime import datetime
import uuid

from pydantic import BaseModel, ConfigDict

from product.domain.jobs import JobStatus, JobTargetType, JobType


class JobRunResponse(BaseModel):
    """Representação serializada de um `JobRun` exposta em `GET /api/v1/jobs/{job_id}`."""

    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    job_type: JobType
    target_type: JobTargetType
    target_id: uuid.UUID
    status: JobStatus
    current_step: str | None
    result_id: uuid.UUID | None
    error_message: str | None
    created_at: datetime
    started_at: datetime | None
    finished_at: datetime | None
