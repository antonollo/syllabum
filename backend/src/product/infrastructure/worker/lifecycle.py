"""Reusable async worker job lifecycle wrapper with step reporting and guaranteed lock release."""

from __future__ import annotations

from collections.abc import Awaitable, Callable
import uuid

from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from contracts import StepReporter
from product.domain.jobs import JobTargetType
from product.infrastructure.db.models.job_run import JobRun
from product.infrastructure.db.repositories.job_run_repository import JobRunRepository
from product.infrastructure.jobs.locks import RedisJobLockManager

JobWorkFn = Callable[[StepReporter], Awaitable[uuid.UUID | None]]


async def execute_job_with_lifecycle(
    *,
    job_id: uuid.UUID,
    target_type: JobTargetType,
    target_id: uuid.UUID,
    session_factory: async_sessionmaker[AsyncSession],
    lock_manager: RedisJobLockManager,
    work: JobWorkFn,
    initial_running_step: str = "Iniciando processamento",
    success_step: str = "Concluído",
) -> JobRun:
    """Executa o ciclo completo de um job em background com observabilidade e liberação de lock."""
    try:
        async with session_factory() as session:
            await JobRunRepository(session).mark_running(
                job_id, current_step=initial_running_step
            )
            await session.commit()

        async def report_step(step_label: str) -> None:
            async with session_factory() as step_session:
                await JobRunRepository(step_session).update_step(
                    job_id, current_step=step_label
                )
                await step_session.commit()
        result_id = await work(report_step)

        async with session_factory() as session:
            job_run = await JobRunRepository(session).mark_succeeded(
                job_id, result_id=result_id, current_step=success_step
            )
            await session.commit()
            return job_run
    except Exception as exc:
        error_message = str(exc) or type(exc).__name__
        async with session_factory() as session:
            await JobRunRepository(session).mark_failed(
                job_id, error_message=error_message
            )
            await session.commit()
        raise
    finally:
        await lock_manager.release(
            target_type=target_type, target_id=target_id, owner_job_id=job_id
        )
