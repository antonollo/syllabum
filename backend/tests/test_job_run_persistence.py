"""PostgreSQL integration tests for `JobRun` ORM model and `JobRunRepository`."""

from __future__ import annotations

import uuid

import pytest
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from product.domain.jobs import JobStatus, JobTargetType, JobType
from product.infrastructure.db.models.job_run import JobRun
from product.infrastructure.db.repositories.job_run_repository import JobRunRepository
from product.infrastructure.db.repositories.user_repository import UserRepository


async def _create_test_user(db_session: AsyncSession, suffix: str) -> uuid.UUID:
    repo = UserRepository(db_session)
    user = await repo.create(
        name=f"User {suffix}",
        email=f"job-test-{suffix}-{uuid.uuid4().hex[:8]}@example.com",
        password_hash="argon2id-test-hash",
    )
    return user.id


@pytest.mark.asyncio
async def test_job_run_lifecycle_queued_running_succeeded(
    db_session: AsyncSession,
) -> None:
    user_id = await _create_test_user(db_session, "success")
    target_id = uuid.uuid4()
    result_id = uuid.uuid4()
    repo = JobRunRepository(db_session)

    created = await repo.create_queued(
        user_id=user_id,
        job_type=JobType.INITIAL_PROPOSAL,
        target_type=JobTargetType.BRIEFING,
        target_id=target_id,
    )
    assert created.status == JobStatus.QUEUED.value
    assert created.started_at is None
    assert created.finished_at is None

    active = await repo.get_active_for_target(
        target_type=JobTargetType.BRIEFING,
        target_id=target_id,
    )
    assert active is not None
    assert active.id == created.id

    running = await repo.mark_running(created.id, current_step="Mapeando fontes")
    assert running.status == JobStatus.RUNNING.value
    assert running.current_step == "Mapeando fontes"
    assert running.started_at is not None

    updated = await repo.update_step(created.id, current_step="Estruturando ementa")
    assert updated.current_step == "Estruturando ementa"

    succeeded = await repo.mark_succeeded(created.id, result_id=result_id)
    assert succeeded.status == JobStatus.SUCCEEDED.value
    assert succeeded.result_id == result_id
    assert succeeded.error_message is None
    assert succeeded.finished_at is not None

    # No longer active once SUCCEEDED
    assert (
        await repo.get_active_for_target(
            target_type=JobTargetType.BRIEFING,
            target_id=target_id,
        )
        is None
    )


@pytest.mark.asyncio
async def test_job_run_failure_and_user_ownership_isolation(
    db_session: AsyncSession,
) -> None:
    owner_id = await _create_test_user(db_session, "owner")
    other_id = await _create_test_user(db_session, "other")
    repo = JobRunRepository(db_session)

    job = await repo.create_queued(
        user_id=owner_id,
        job_type=JobType.SYNTHESIZE_PATH,
        target_type=JobTargetType.PROPOSAL_VERSION,
        target_id=uuid.uuid4(),
    )

    assert await repo.get_by_id_for_user(job_id=job.id, user_id=owner_id) is not None
    assert await repo.get_by_id_for_user(job_id=job.id, user_id=other_id) is None

    failed = await repo.mark_failed(job.id, error_message="Timeout simulado no motor")
    assert failed.status == JobStatus.FAILED.value
    assert failed.error_message == "Timeout simulado no motor"
    assert failed.finished_at is not None


@pytest.mark.asyncio
async def test_job_run_check_constraint_rejects_invalid_status(
    db_session: AsyncSession,
) -> None:
    user_id = await _create_test_user(db_session, "invalid-status")
    bad_job = JobRun(
        user_id=user_id,
        job_type=JobType.INITIAL_PROPOSAL.value,
        target_type=JobTargetType.BRIEFING.value,
        target_id=uuid.uuid4(),
        status="INVALID_STATUS",
    )

    with pytest.raises(IntegrityError):
        async with db_session.begin_nested():
            db_session.add(bad_job)
            await db_session.flush()
