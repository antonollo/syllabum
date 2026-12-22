"""Integration tests covering `specs/async-jobs/spec.md` (locks, dispatcher, ARQ worker, polling)."""

from __future__ import annotations

import asyncio
from collections.abc import AsyncIterator
import uuid

from arq import create_pool
from httpx import ASGITransport, AsyncClient
import pytest
from sqlalchemy import delete

from ai_engine import FakeLearningEngineAdapter
from contracts import (
    BriefingInput,
    FeedbackInput,
    FeedbackRevisionOutput,
    LearningEnginePort,
    ProjectScale,
    ProposalPayload,
    StepReporter,
    SynthesizedLearningPath,
)
from product.config import Settings
from product.domain.jobs import JobConflictError, JobStatus, JobTargetType, JobType
from product.infrastructure.db.models.user import User
from product.infrastructure.db.repositories.job_run_repository import JobRunRepository
from product.infrastructure.db.repositories.user_repository import UserRepository
from product.infrastructure.db.session import create_db_engine, create_session_factory
from product.infrastructure.jobs import (
    JobDispatcher,
    RedisJobLockManager,
    build_job_lock_key,
)
from product.infrastructure.redis import close_redis_client, create_redis_client
from product.infrastructure.security.sessions import build_session_key
from product.infrastructure.worker import (
    WorkerSettings,
    on_shutdown,
    on_startup,
    run_feedback_revision_job,
    run_initial_proposal_job,
    run_synthesize_path_job,
)
from product.main import create_app

ALLOWED_ORIGIN = "http://localhost:5173"


def _sample_briefing() -> BriefingInput:
    return BriefingInput(
        topic="Arquitetura de APIs Assíncronas com FastAPI",
        practical_goal="Construir um serviço com fila ARQ, Redis e PostgreSQL",
        prior_knowledge="Python intermediário e HTTP básico",
        stack_context="Python 3.12, FastAPI, SQLAlchemy Async, ARQ, Redis",
        project_scale=ProjectScale.SMALL,
        additional_notes="Sem Docker Swarm ou Kubernetes",
    )


async def _cleanup_user(session_factory, user_id: uuid.UUID) -> None:
    async with session_factory() as session:
        await session.execute(delete(User).where(User.id == user_id))
        await session.commit()


async def _cleanup_arq_job(arq_pool, job_id: uuid.UUID) -> None:
    await arq_pool.zrem("arq:queue", str(job_id))
    await arq_pool.delete(f"arq:job:{job_id}", f"arq:result:{job_id}")


class _PausingLearningEngine:
    """Wrapper de `FakeLearningEngineAdapter` que pausa em uma etapa intermediária para teste de polling."""

    def __init__(self, *, step_reached: asyncio.Event, allow_continue: asyncio.Event) -> None:
        self._delegate = FakeLearningEngineAdapter()
        self._step_reached = step_reached
        self._allow_continue = allow_continue
        self.observed_step: str | None = None

    async def generate_initial_proposal(
        self, briefing: BriefingInput, *, on_step: StepReporter | None = None
    ) -> ProposalPayload:
        async def _intercepting_step(label: str) -> None:
            if on_step is not None:
                await on_step(label)
            if "Mapeando fontes" in label:
                self.observed_step = label
                self._step_reached.set()
                await self._allow_continue.wait()

        return await self._delegate.generate_initial_proposal(
            briefing, on_step=_intercepting_step
        )

    async def revise_proposal_with_feedback(
        self,
        briefing: BriefingInput,
        feedback: FeedbackInput,
        *,
        on_step: StepReporter | None = None,
    ) -> FeedbackRevisionOutput:
        return await self._delegate.revise_proposal_with_feedback(
            briefing, feedback, on_step=on_step
        )

    async def synthesize_learning_path(
        self,
        briefing: BriefingInput,
        approved_proposal: ProposalPayload,
        *,
        on_step: StepReporter | None = None,
    ) -> SynthesizedLearningPath:
        return await self._delegate.synthesize_learning_path(
            briefing, approved_proposal, on_step=on_step
        )


class _FailingLearningEngine:
    """Stub de `LearningEnginePort` que falha no meio da execução após reportar uma etapa."""

    def __init__(self, error_message: str) -> None:
        self._error_message = error_message

    async def generate_initial_proposal(
        self, briefing: BriefingInput, *, on_step: StepReporter | None = None
    ) -> ProposalPayload:
        if on_step is not None:
            await on_step("Consultando fontes externas")
        raise RuntimeError(self._error_message)

    async def revise_proposal_with_feedback(
        self,
        briefing: BriefingInput,
        feedback: FeedbackInput,
        *,
        on_step: StepReporter | None = None,
    ) -> FeedbackRevisionOutput:
        raise RuntimeError(self._error_message)

    async def synthesize_learning_path(
        self,
        briefing: BriefingInput,
        approved_proposal: ProposalPayload,
        *,
        on_step: StepReporter | None = None,
    ) -> SynthesizedLearningPath:
        raise RuntimeError(self._error_message)


class _BrokenArqPool:
    """Fake de `ArqRedis` que simula falha de enfileiramento após persistência no Postgres."""

    async def enqueue_job(self, *args, **kwargs):
        raise RuntimeError("Fila ARQ indisponível")


@pytest.fixture
async def live_app_client() -> AsyncIterator[tuple[AsyncClient, object]]:
    """App FastAPI real (sem savepoint override) para validar visibilidade entre conexões (worker <-> polling)."""
    settings = Settings(cors_origins=ALLOWED_ORIGIN, job_lock_ttl_seconds=120)
    app = create_app(settings=settings)
    async with app.router.lifespan_context(app):
        transport = ASGITransport(app=app)
        async with AsyncClient(transport=transport, base_url="http://testserver") as client:
            yield client, app


async def test_lock_acquire_is_atomic_and_blocks_duplicate_owner() -> None:
    settings = Settings()
    redis = create_redis_client(settings.redis_url)
    manager = RedisJobLockManager(redis, default_ttl_seconds=60)
    target_id = uuid.uuid4()
    lock_key = build_job_lock_key(JobTargetType.BRIEFING, target_id)
    job_a = uuid.uuid4()
    job_b = uuid.uuid4()

    try:
        assert await manager.acquire(
            target_type=JobTargetType.BRIEFING,
            target_id=target_id,
            owner_job_id=job_a,
        )
        assert await manager.get_owner(
            target_type=JobTargetType.BRIEFING, target_id=target_id
        ) == str(job_a)

        ttl = await redis.ttl(lock_key)
        assert 0 < ttl <= 60

        # Segunda tentativa concorrente para o mesmo alvo deve ser rejeitada atomicamente.
        assert not await manager.acquire(
            target_type=JobTargetType.BRIEFING,
            target_id=target_id,
            owner_job_id=job_b,
        )
        assert await manager.get_owner(
            target_type=JobTargetType.BRIEFING, target_id=target_id
        ) == str(job_a)
    finally:
        await redis.delete(lock_key)
        await close_redis_client(redis)


async def test_lock_release_only_deletes_when_owner_matches() -> None:
    settings = Settings()
    redis = create_redis_client(settings.redis_url)
    manager = RedisJobLockManager(redis, default_ttl_seconds=60)
    target_id = uuid.uuid4()
    lock_key = build_job_lock_key(JobTargetType.BRIEFING, target_id)
    job_a = uuid.uuid4()
    job_b = uuid.uuid4()

    try:
        assert await manager.acquire(
            target_type=JobTargetType.BRIEFING,
            target_id=target_id,
            owner_job_id=job_a,
        )

        # Outro worker/job NÃO pode apagar o lock pertencente a `job_a`.
        assert not await manager.release(
            target_type=JobTargetType.BRIEFING,
            target_id=target_id,
            owner_job_id=job_b,
        )
        assert await manager.get_owner(
            target_type=JobTargetType.BRIEFING, target_id=target_id
        ) == str(job_a)

        # O próprio dono consegue liberar e abrir caminho para o próximo job.
        assert await manager.release(
            target_type=JobTargetType.BRIEFING,
            target_id=target_id,
            owner_job_id=job_a,
        )
        assert await manager.get_owner(
            target_type=JobTargetType.BRIEFING, target_id=target_id
        ) is None

        assert await manager.acquire(
            target_type=JobTargetType.BRIEFING,
            target_id=target_id,
            owner_job_id=job_b,
        )
    finally:
        await redis.delete(lock_key)
        await close_redis_client(redis)


async def test_dispatcher_enqueues_queued_job_and_rejects_concurrent_duplicate() -> None:
    settings = Settings()
    engine = create_db_engine(settings.database_url)
    session_factory = create_session_factory(engine)
    redis = create_redis_client(settings.redis_url)
    arq_pool = await create_pool(settings.arq_redis_settings)
    lock_manager = RedisJobLockManager(redis, default_ttl_seconds=60)

    target_id = uuid.uuid4()
    lock_key = build_job_lock_key(JobTargetType.BRIEFING, target_id)
    created_user_id: uuid.UUID | None = None
    dispatched_job_id: uuid.UUID | None = None

    try:
        async with session_factory() as session:
            user = await UserRepository(session).create(
                name="Dispatch User",
                email=f"dispatch-{uuid.uuid4().hex[:8]}@example.com",
                password_hash="argon2id-placeholder",
            )
            await session.commit()
            created_user_id = user.id

        async with session_factory() as session:
            dispatcher = JobDispatcher(
                session=session,
                lock_manager=lock_manager,
                arq_pool=arq_pool,
            )
            job_run = await dispatcher.dispatch(
                user_id=created_user_id,
                job_type=JobType.INITIAL_PROPOSAL,
                target_type=JobTargetType.BRIEFING,
                target_id=target_id,
                payload={"briefing": _sample_briefing().model_dump(mode="json")},
            )
            dispatched_job_id = job_run.id

            assert job_run.status == JobStatus.QUEUED.value
            assert await lock_manager.get_owner(
                target_type=JobTargetType.BRIEFING, target_id=target_id
            ) == str(job_run.id)

            queued_jobs = await arq_pool.queued_jobs()
            assert any(j.job_id == str(job_run.id) for j in queued_jobs)

            # Disparo concorrente para o mesmo briefing deve falhar com JobConflictError.
            with pytest.raises(JobConflictError) as exc_info:
                await dispatcher.dispatch(
                    user_id=created_user_id,
                    job_type=JobType.INITIAL_PROPOSAL,
                    target_type=JobTargetType.BRIEFING,
                    target_id=target_id,
                    payload={"briefing": _sample_briefing().model_dump(mode="json")},
                )
            assert exc_info.value.active_job_id == str(job_run.id)
    finally:
        if dispatched_job_id is not None:
            await _cleanup_arq_job(arq_pool, dispatched_job_id)
        await redis.delete(lock_key)
        if created_user_id is not None:
            await _cleanup_user(session_factory, created_user_id)
        await arq_pool.aclose()
        await close_redis_client(redis)
        await engine.dispose()


async def test_dispatcher_releases_lock_and_marks_failed_when_arq_enqueue_fails() -> None:
    settings = Settings()
    engine = create_db_engine(settings.database_url)
    session_factory = create_session_factory(engine)
    redis = create_redis_client(settings.redis_url)
    lock_manager = RedisJobLockManager(redis, default_ttl_seconds=60)

    target_id = uuid.uuid4()
    lock_key = build_job_lock_key(JobTargetType.BRIEFING, target_id)
    created_user_id: uuid.UUID | None = None

    try:
        async with session_factory() as session:
            user = await UserRepository(session).create(
                name="Broken Queue User",
                email=f"broken-q-{uuid.uuid4().hex[:8]}@example.com",
                password_hash="argon2id-placeholder",
            )
            await session.commit()
            created_user_id = user.id

        async with session_factory() as session:
            dispatcher = JobDispatcher(
                session=session,
                lock_manager=lock_manager,
                arq_pool=_BrokenArqPool(),  # type: ignore[arg-type]
            )
            with pytest.raises(RuntimeError, match="Fila ARQ indisponível"):
                await dispatcher.dispatch(
                    user_id=created_user_id,
                    job_type=JobType.INITIAL_PROPOSAL,
                    target_type=JobTargetType.BRIEFING,
                    target_id=target_id,
                )

        # O lock deve ter sido liberado e não pode haver job preso em QUEUED.
        assert await lock_manager.get_owner(
            target_type=JobTargetType.BRIEFING, target_id=target_id
        ) is None
        async with session_factory() as session:
            active = await JobRunRepository(session).get_active_for_target(
                target_type=JobTargetType.BRIEFING,
                target_id=target_id,
            )
            assert active is None
    finally:
        await redis.delete(lock_key)
        if created_user_id is not None:
            await _cleanup_user(session_factory, created_user_id)
        await close_redis_client(redis)
        await engine.dispose()


async def test_worker_updates_intermediate_steps_visible_via_polling_and_releases_lock_on_success(
    live_app_client: tuple[AsyncClient, object],
) -> None:
    client, app = live_app_client
    email = f"poll-{uuid.uuid4().hex[:8]}@example.com"
    target_id = uuid.uuid4()
    expected_result_id = uuid.uuid4()
    lock_key = build_job_lock_key(JobTargetType.BRIEFING, target_id)
    created_user_id: uuid.UUID | None = None
    session_token: str | None = None
    dispatched_job_id: uuid.UUID | None = None

    try:
        reg = await client.post(
            "/api/v1/auth/register",
            headers={"Origin": ALLOWED_ORIGIN},
            json={
                "name": "Polling User",
                "email": email,
                "password": "SenhaSuperSegura!2026",
            },
        )
        assert reg.status_code == 201
        created_user_id = uuid.UUID(reg.json()["id"])
        session_token = client.cookies.get("syllabum_session")

        lock_manager = RedisJobLockManager(app.state.redis, default_ttl_seconds=120)
        payload = {
            "briefing": _sample_briefing().model_dump(mode="json"),
            "result_id": str(expected_result_id),
        }
        async with app.state.session_factory() as session:
            dispatcher = JobDispatcher(
                session=session,
                lock_manager=lock_manager,
                arq_pool=app.state.arq_pool,
            )
            job_run = await dispatcher.dispatch(
                user_id=created_user_id,
                job_type=JobType.INITIAL_PROPOSAL,
                target_type=JobTargetType.BRIEFING,
                target_id=target_id,
                payload=payload,
            )
            dispatched_job_id = job_run.id

        # 1) Antes do worker rodar, o polling retorna QUEUED.
        queued_res = await client.get(f"/api/v1/jobs/{dispatched_job_id}")
        assert queued_res.status_code == 200
        assert queued_res.json()["status"] == "QUEUED"

        # 2) Inicia o worker com motor pausável para observar RUNNING + current_step via polling real.
        step_reached = asyncio.Event()
        allow_continue = asyncio.Event()
        pausing_engine = _PausingLearningEngine(
            step_reached=step_reached,
            allow_continue=allow_continue,
        )
        assert isinstance(pausing_engine, LearningEnginePort)

        worker_ctx = {
            "session_factory": app.state.session_factory,
            "lock_manager": lock_manager,
            "learning_engine": pausing_engine,
        }
        worker_task = asyncio.create_task(
            run_initial_proposal_job(
                worker_ctx,
                str(dispatched_job_id),
                JobTargetType.BRIEFING.value,
                str(target_id),
                payload,
            )
        )

        await asyncio.wait_for(step_reached.wait(), timeout=5.0)
        running_res = await client.get(f"/api/v1/jobs/{dispatched_job_id}")
        assert running_res.status_code == 200
        running_body = running_res.json()
        assert running_body["status"] == "RUNNING"
        assert running_body["current_step"] == pausing_engine.observed_step
        assert running_body["started_at"] is not None
        assert running_body["finished_at"] is None
        assert await lock_manager.get_owner(
            target_type=JobTargetType.BRIEFING, target_id=target_id
        ) == str(dispatched_job_id)

        # 3) Libera o worker para concluir e verifica SUCCEEDED + result_id + liberação do lock.
        allow_continue.set()
        await asyncio.wait_for(worker_task, timeout=5.0)

        done_res = await client.get(f"/api/v1/jobs/{dispatched_job_id}")
        assert done_res.status_code == 200
        done_body = done_res.json()
        assert done_body["status"] == "SUCCEEDED"
        assert done_body["result_id"] == str(expected_result_id)
        assert done_body["error_message"] is None
        assert done_body["finished_at"] is not None
        assert await lock_manager.get_owner(
            target_type=JobTargetType.BRIEFING, target_id=target_id
        ) is None
    finally:
        if dispatched_job_id is not None:
            await _cleanup_arq_job(app.state.arq_pool, dispatched_job_id)
        await app.state.redis.delete(lock_key)
        if session_token:
            await app.state.redis.delete(build_session_key(session_token))
        if created_user_id is not None:
            await _cleanup_user(app.state.session_factory, created_user_id)


async def test_worker_failure_marks_job_failed_releases_lock_and_allows_retry(
    live_app_client: tuple[AsyncClient, object],
) -> None:
    client, app = live_app_client
    email = f"fail-{uuid.uuid4().hex[:8]}@example.com"
    target_id = uuid.uuid4()
    lock_key = build_job_lock_key(JobTargetType.BRIEFING, target_id)
    created_user_id: uuid.UUID | None = None
    session_token: str | None = None
    job_ids_to_clean: list[uuid.UUID] = []

    try:
        reg = await client.post(
            "/api/v1/auth/register",
            headers={"Origin": ALLOWED_ORIGIN},
            json={
                "name": "Failure User",
                "email": email,
                "password": "SenhaSuperSegura!2026",
            },
        )
        assert reg.status_code == 201
        created_user_id = uuid.UUID(reg.json()["id"])
        session_token = client.cookies.get("syllabum_session")

        lock_manager = RedisJobLockManager(app.state.redis, default_ttl_seconds=120)
        payload = {"briefing": _sample_briefing().model_dump(mode="json")}

        async with app.state.session_factory() as session:
            dispatcher = JobDispatcher(
                session=session,
                lock_manager=lock_manager,
                arq_pool=app.state.arq_pool,
            )
            first_job = await dispatcher.dispatch(
                user_id=created_user_id,
                job_type=JobType.INITIAL_PROPOSAL,
                target_type=JobTargetType.BRIEFING,
                target_id=target_id,
                payload=payload,
            )
            job_ids_to_clean.append(first_job.id)

        worker_ctx = {
            "session_factory": app.state.session_factory,
            "lock_manager": lock_manager,
            "learning_engine": _FailingLearningEngine("Timeout simulado do provedor de IA"),
        }
        with pytest.raises(RuntimeError, match="Timeout simulado do provedor de IA"):
            await run_initial_proposal_job(
                worker_ctx,
                str(first_job.id),
                JobTargetType.BRIEFING.value,
                str(target_id),
                payload,
            )

        failed_res = await client.get(f"/api/v1/jobs/{first_job.id}")
        assert failed_res.status_code == 200
        failed_body = failed_res.json()
        assert failed_body["status"] == "FAILED"
        assert "Timeout simulado do provedor de IA" in failed_body["error_message"]
        assert failed_body["finished_at"] is not None

        # Lock liberado no `finally` deve permitir uma nova tentativa imediata para o mesmo alvo.
        assert await lock_manager.get_owner(
            target_type=JobTargetType.BRIEFING, target_id=target_id
        ) is None

        async with app.state.session_factory() as session:
            dispatcher = JobDispatcher(
                session=session,
                lock_manager=lock_manager,
                arq_pool=app.state.arq_pool,
            )
            retry_job = await dispatcher.dispatch(
                user_id=created_user_id,
                job_type=JobType.INITIAL_PROPOSAL,
                target_type=JobTargetType.BRIEFING,
                target_id=target_id,
                payload=payload,
            )
            job_ids_to_clean.append(retry_job.id)
            assert retry_job.id != first_job.id
            assert retry_job.status == JobStatus.QUEUED.value
    finally:
        for jid in job_ids_to_clean:
            await _cleanup_arq_job(app.state.arq_pool, jid)
        await app.state.redis.delete(lock_key)
        if session_token:
            await app.state.redis.delete(build_session_key(session_token))
        if created_user_id is not None:
            await _cleanup_user(app.state.session_factory, created_user_id)


async def test_worker_startup_and_tasks_cover_feedback_revision_and_synthesis() -> None:
    ctx: dict[str, object] = {}
    await on_startup(ctx)

    created_user_id: uuid.UUID | None = None
    briefing_id = uuid.uuid4()
    proposal_version_id = uuid.uuid4()
    lock_keys = [
        build_job_lock_key(JobTargetType.BRIEFING, briefing_id),
        build_job_lock_key(JobTargetType.PROPOSAL_VERSION, proposal_version_id),
    ]

    try:
        assert isinstance(ctx["learning_engine"], LearningEnginePort)
        assert callable(ctx.get("on_initial_proposal_result"))
        assert callable(ctx.get("on_feedback_revision_result"))
        assert callable(ctx.get("on_synthesize_path_result"))
        assert WorkerSettings.max_tries == 1
        assert len(WorkerSettings.functions) == 3

        # Este teste valida o lifecycle isolado da fila sem criar registros em `briefings`.
        ctx["on_feedback_revision_result"] = None
        ctx["on_synthesize_path_result"] = None

        session_factory = ctx["session_factory"]
        lock_manager: RedisJobLockManager = ctx["lock_manager"]  # type: ignore[assignment]
        engine: FakeLearningEngineAdapter = ctx["learning_engine"]  # type: ignore[assignment]

        async with session_factory() as session:
            user = await UserRepository(session).create(
                name="Worker Flow User",
                email=f"worker-flow-{uuid.uuid4().hex[:8]}@example.com",
                password_hash="argon2id-placeholder",
            )
            await session.commit()
            created_user_id = user.id

        briefing = _sample_briefing()
        initial_proposal = await engine.generate_initial_proposal(briefing)
        feedback = FeedbackInput(
            previous_version_number=1,
            previous_proposal=initial_proposal,
            user_feedback="Incluir uma seção prática sobre Docker e monitoramento de fila",
        )

        # Feedback revision task
        rev_job_id = uuid.uuid4()
        assert await lock_manager.acquire(
            target_type=JobTargetType.BRIEFING,
            target_id=briefing_id,
            owner_job_id=rev_job_id,
        )
        async with session_factory() as session:
            await JobRunRepository(session).create_queued(
                job_id=rev_job_id,
                user_id=created_user_id,
                job_type=JobType.FEEDBACK_REVISION,
                target_type=JobTargetType.BRIEFING,
                target_id=briefing_id,
            )
            await session.commit()

        await run_feedback_revision_job(
            ctx,
            str(rev_job_id),
            JobTargetType.BRIEFING.value,
            str(briefing_id),
            {
                "briefing": briefing.model_dump(mode="json"),
                "feedback": feedback.model_dump(mode="json"),
            },
        )
        async with session_factory() as session:
            rev_run = await JobRunRepository(session).get_by_id(rev_job_id)
            assert rev_run is not None
            assert rev_run.status == JobStatus.SUCCEEDED.value
            assert rev_run.result_id is not None
        assert await lock_manager.get_owner(
            target_type=JobTargetType.BRIEFING, target_id=briefing_id
        ) is None

        # Learning path synthesis task
        synth_job_id = uuid.uuid4()
        assert await lock_manager.acquire(
            target_type=JobTargetType.PROPOSAL_VERSION,
            target_id=proposal_version_id,
            owner_job_id=synth_job_id,
        )
        async with session_factory() as session:
            await JobRunRepository(session).create_queued(
                job_id=synth_job_id,
                user_id=created_user_id,
                job_type=JobType.SYNTHESIZE_PATH,
                target_type=JobTargetType.PROPOSAL_VERSION,
                target_id=proposal_version_id,
            )
            await session.commit()

        await run_synthesize_path_job(
            ctx,
            str(synth_job_id),
            JobTargetType.PROPOSAL_VERSION.value,
            str(proposal_version_id),
            {
                "briefing": briefing.model_dump(mode="json"),
                "approved_proposal": initial_proposal.model_dump(mode="json"),
            },
        )
        async with session_factory() as session:
            synth_run = await JobRunRepository(session).get_by_id(synth_job_id)
            assert synth_run is not None
            assert synth_run.status == JobStatus.SUCCEEDED.value
            assert synth_run.result_id is not None
        assert await lock_manager.get_owner(
            target_type=JobTargetType.PROPOSAL_VERSION, target_id=proposal_version_id
        ) is None
    finally:
        redis = ctx.get("redis")
        if redis is not None:
            await redis.delete(*lock_keys)
        if created_user_id is not None and "session_factory" in ctx:
            await _cleanup_user(ctx["session_factory"], created_user_id)
        await on_shutdown(ctx)


async def test_get_job_endpoint_enforces_authentication_and_user_isolation(
    live_app_client: tuple[AsyncClient, object],
) -> None:
    client, app = live_app_client
    owner_email = f"owner-{uuid.uuid4().hex[:8]}@example.com"
    other_email = f"other-{uuid.uuid4().hex[:8]}@example.com"
    created_user_ids: list[uuid.UUID] = []
    tokens_to_clean: list[str] = []

    try:
        # Sem cookie -> 401
        anon = await client.get(f"/api/v1/jobs/{uuid.uuid4()}")
        assert anon.status_code == 401

        # Cria usuário dono do job
        owner_reg = await client.post(
            "/api/v1/auth/register",
            headers={"Origin": ALLOWED_ORIGIN},
            json={
                "name": "Owner User",
                "email": owner_email,
                "password": "SenhaSuperSegura!2026",
            },
        )
        assert owner_reg.status_code == 201
        owner_id = uuid.UUID(owner_reg.json()["id"])
        created_user_ids.append(owner_id)
        owner_token = client.cookies.get("syllabum_session")
        assert owner_token is not None
        tokens_to_clean.append(owner_token)

        async with app.state.session_factory() as session:
            owner_job = await JobRunRepository(session).create_queued(
                user_id=owner_id,
                job_type=JobType.INITIAL_PROPOSAL,
                target_type=JobTargetType.BRIEFING,
                target_id=uuid.uuid4(),
            )
            await session.commit()

        # Dono vê o próprio job (200) e recebe 404 para UUID inexistente
        own_res = await client.get(f"/api/v1/jobs/{owner_job.id}")
        assert own_res.status_code == 200
        assert own_res.json()["id"] == str(owner_job.id)

        missing_res = await client.get(f"/api/v1/jobs/{uuid.uuid4()}")
        assert missing_res.status_code == 404

        # Outro usuário autenticado recebe 404 ao tentar consultar job do primeiro usuário
        client.cookies.clear()
        other_reg = await client.post(
            "/api/v1/auth/register",
            headers={"Origin": ALLOWED_ORIGIN},
            json={
                "name": "Other User",
                "email": other_email,
                "password": "SenhaSuperSegura!2026",
            },
        )
        assert other_reg.status_code == 201
        created_user_ids.append(uuid.UUID(other_reg.json()["id"]))
        other_token = client.cookies.get("syllabum_session")
        assert other_token is not None
        tokens_to_clean.append(other_token)

        forbidden_as_not_found = await client.get(f"/api/v1/jobs/{owner_job.id}")
        assert forbidden_as_not_found.status_code == 404
    finally:
        for tok in tokens_to_clean:
            await app.state.redis.delete(build_session_key(tok))
        for uid in created_user_ids:
            await _cleanup_user(app.state.session_factory, uid)
