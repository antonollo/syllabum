"""Authenticated polling routes for asynchronous background jobs."""

from __future__ import annotations

import uuid

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession

from product.api.dependencies import get_current_user, get_db_session
from product.api.schemas.jobs import JobRunResponse
from product.infrastructure.db.models.user import User
from product.infrastructure.db.repositories.job_run_repository import JobRunRepository

router = APIRouter(prefix="/api/v1/jobs", tags=["jobs"])


@router.get("/{job_id}", response_model=JobRunResponse)
async def get_job_status(
    job_id: uuid.UUID,
    current_user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_db_session),
) -> JobRunResponse:
    """Consulta o status atual, etapa (`current_step`), resultado ou erro de um job do usuário."""
    job_run = await JobRunRepository(session).get_by_id_for_user(
        job_id=job_id,
        user_id=current_user.id,
    )
    if job_run is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Job não encontrado.",
        )
    return JobRunResponse.model_validate(job_run)
