"""Job dispatcher coordinating Redis lock acquisition, Postgres persistence, and ARQ enqueue."""

from __future__ import annotations

from typing import Any
import uuid

from arq.connections import ArqRedis
from sqlalchemy.ext.asyncio import AsyncSession

from product.domain.jobs import JobConflictError, JobTargetType, JobType
from product.infrastructure.db.models.job_run import JobRun
from product.infrastructure.db.repositories.job_run_repository import JobRunRepository
from product.infrastructure.jobs.locks import RedisJobLockManager

JOB_TYPE_TO_ARQ_TASK: dict[JobType, str] = {
    JobType.INITIAL_PROPOSAL: "run_initial_proposal_job",
    JobType.FEEDBACK_REVISION: "run_feedback_revision_job",
    JobType.SYNTHESIZE_PATH: "run_synthesize_path_job",
}


class JobDispatcher:
    """Orquestra o disparo não-bloqueante de jobs assíncronos.

    Fluxo atômico de disparo:
        1. Adquire o lock distribuído no Redis (`SET NX EX`) com o `job_id` pré-gerado.
           Se já existir job ativo no mesmo alvo, levanta `JobConflictError`.
        2. Persiste o `JobRun` em estado `QUEUED` no PostgreSQL e faz `commit()`
           (garantindo visibilidade imediata para o processo separado do worker ARQ).
        3. Enfileira a task correspondente no ARQ usando `_job_id=str(job_id)`.
        4. Em caso de erro antes de concluir o enfileiramento, desfaz/marca falha no banco
           e libera o lock no Redis para não deixar o recurso travado.
    """

    def __init__(
        self,
        *,
        session: AsyncSession,
        lock_manager: RedisJobLockManager,
        arq_pool: ArqRedis,
    ) -> None:
        self._session = session
        self._lock_manager = lock_manager
        self._arq_pool = arq_pool

    async def dispatch(
        self,
        *,
        user_id: uuid.UUID,
        job_type: JobType,
        target_type: JobTargetType,
        target_id: uuid.UUID,
        payload: dict[str, Any] | None = None,
        initial_step: str = "Na fila para processamento",
    ) -> JobRun:
        """Adquire lock, grava `JobRun(QUEUED)` no Postgres e enfileira a task no ARQ."""
        job_id = uuid.uuid4()
        acquired = await self._lock_manager.acquire(
            target_type=target_type,
            target_id=target_id,
            owner_job_id=job_id,
        )
        if not acquired:
            active_owner = await self._lock_manager.get_owner(
                target_type=target_type,
                target_id=target_id,
            )
            if active_owner is None:
                active_job = await JobRunRepository(self._session).get_active_for_target(
                    target_type=target_type,
                    target_id=target_id,
                )
                active_owner = str(active_job.id) if active_job is not None else None
            raise JobConflictError(
                target_type=target_type,
                target_id=target_id,
                active_job_id=active_owner,
            )

        repo = JobRunRepository(self._session)
        committed = False
        try:
            job_run = await repo.create_queued(
                job_id=job_id,
                user_id=user_id,
                job_type=job_type,
                target_type=target_type,
                target_id=target_id,
                initial_step=initial_step,
            )
            await self._session.commit()
            committed = True

            task_name = JOB_TYPE_TO_ARQ_TASK[job_type]
            enqueued = await self._arq_pool.enqueue_job(
                task_name,
                str(job_run.id),
                target_type.value,
                str(target_id),
                payload or {},
                _job_id=str(job_run.id),
            )
            if enqueued is None:
                raise RuntimeError(
                    f"ARQ recusou o enfileiramento do job '{job_run.id}' na task '{task_name}'."
                )
            return job_run
        except Exception as exc:
            if not committed:
                await self._session.rollback()
            else:
                await repo.mark_failed(
                    job_id,
                    error_message=f"Falha ao enfileirar job no ARQ: {exc}",
                    current_step="Falha ao enfileirar job",
                )
                await self._session.commit()
            await self._lock_manager.release(
                target_type=target_type,
                target_id=target_id,
                owner_job_id=job_id,
            )
            raise
