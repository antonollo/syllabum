"""Async PostgreSQL repository for `JobRun` lifecycle persistence."""

from __future__ import annotations

from datetime import UTC, datetime
import uuid

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from product.domain.jobs import (
    ACTIVE_JOB_STATUSES,
    JobNotFoundError,
    JobStatus,
    JobTargetType,
    JobType,
)
from product.infrastructure.db.models.job_run import JobRun


class JobRunRepository:
    """Repositório assíncrono para criação e atualização de `JobRun` no PostgreSQL."""

    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def create_queued(
        self,
        *,
        user_id: uuid.UUID,
        job_type: JobType,
        target_type: JobTargetType,
        target_id: uuid.UUID,
        initial_step: str = "Na fila para processamento",
        job_id: uuid.UUID | None = None,
    ) -> JobRun:
        """Persiste um novo `JobRun` em estado `QUEUED` antes do enfileiramento no ARQ."""
        job_run = JobRun(
            id=job_id or uuid.uuid4(),
            user_id=user_id,
            job_type=job_type.value,
            target_type=target_type.value,
            target_id=target_id,
            status=JobStatus.QUEUED.value,
            current_step=initial_step,
        )
        self._session.add(job_run)
        await self._session.flush()
        return job_run

    async def get_by_id(self, job_id: uuid.UUID) -> JobRun | None:
        """Busca um `JobRun` pelo UUID sem filtro de usuário (uso interno do worker)."""
        return await self._session.get(JobRun, job_id)

    async def get_by_id_for_user(
        self, *, job_id: uuid.UUID, user_id: uuid.UUID
    ) -> JobRun | None:
        """Busca um `JobRun` garantindo isolamento estrito pelo `user_id` proprietário."""
        stmt = select(JobRun).where(JobRun.id == job_id, JobRun.user_id == user_id)
        result = await self._session.execute(stmt)
        return result.scalar_one_or_none()

    async def get_active_for_target(
        self, *, target_type: JobTargetType, target_id: uuid.UUID
    ) -> JobRun | None:
        """Retorna eventual job ainda ativo (`QUEUED` ou `RUNNING`) para um alvo."""
        active_values = [status.value for status in ACTIVE_JOB_STATUSES]
        stmt = (
            select(JobRun)
            .where(
                JobRun.target_type == target_type.value,
                JobRun.target_id == target_id,
                JobRun.status.in_(active_values),
            )
            .order_by(JobRun.created_at.desc())
            .limit(1)
        )
        result = await self._session.execute(stmt)
        return result.scalar_one_or_none()

    async def mark_running(self, job_id: uuid.UUID, *, current_step: str) -> JobRun:
        """Transiciona o job para `RUNNING`, registrando `started_at` e a etapa atual."""
        job = await self._require_job(job_id)
        job.status = JobStatus.RUNNING.value
        job.current_step = current_step
        if job.started_at is None:
            job.started_at = datetime.now(UTC)
        await self._session.flush()
        return job

    async def update_step(self, job_id: uuid.UUID, *, current_step: str) -> JobRun:
        """Atualiza a etapa descritiva em execução (`current_step`) para leitura no polling."""
        job = await self._require_job(job_id)
        job.current_step = current_step
        await self._session.flush()
        return job

    async def mark_succeeded(
        self,
        job_id: uuid.UUID,
        *,
        result_id: uuid.UUID | None = None,
        current_step: str = "Concluído",
    ) -> JobRun:
        """Marca o job como `SUCCEEDED`, registrando o `result_id` e `finished_at`."""
        job = await self._require_job(job_id)
        job.status = JobStatus.SUCCEEDED.value
        job.current_step = current_step
        job.result_id = result_id
        job.error_message = None
        job.finished_at = datetime.now(UTC)
        await self._session.flush()
        return job

    async def mark_failed(
        self,
        job_id: uuid.UUID,
        *,
        error_message: str,
        current_step: str = "Falha no processamento",
    ) -> JobRun:
        """Marca o job como `FAILED` com diagnóstico legível e `finished_at`."""
        job = await self._require_job(job_id)
        job.status = JobStatus.FAILED.value
        job.current_step = current_step
        job.error_message = error_message
        job.finished_at = datetime.now(UTC)
        await self._session.flush()
        return job

    async def _require_job(self, job_id: uuid.UUID) -> JobRun:
        job = await self.get_by_id(job_id)
        if job is None:
            raise JobNotFoundError(job_id)
        return job
