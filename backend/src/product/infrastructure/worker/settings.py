"""ARQ worker composition root (`arq product.infrastructure.worker.settings.WorkerSettings`)."""

from __future__ import annotations

from typing import Any
import uuid

from ai_engine import FakeLearningEngineAdapter
from contracts import (
    FeedbackInput,
    FeedbackRevisionOutput,
    LearningEnginePort,
    ProposalPayload,
)
from product.application.briefing_service import BriefingService
from product.config import Settings, get_settings
from product.infrastructure.db.session import create_db_engine, create_session_factory
from product.infrastructure.jobs.locks import RedisJobLockManager
from product.infrastructure.redis import close_redis_client, create_redis_client
from product.infrastructure.worker.tasks import (
    JobResultContext,
    run_feedback_revision_job,
    run_initial_proposal_job,
    run_synthesize_path_job,
)


def _resolve_briefing_id(result_ctx: JobResultContext) -> uuid.UUID:
    raw = result_ctx.payload.get("briefing_id")
    if isinstance(raw, str) and raw:
        return uuid.UUID(raw)
    return result_ctx.target_id


async def persist_initial_proposal_result(
    result_ctx: JobResultContext,
    proposal: ProposalPayload,
) -> uuid.UUID:
    """Persiste `v1 (DRAFT)` ao concluir o job `INITIAL_PROPOSAL` e retorna `proposal.id`."""
    briefing_id = _resolve_briefing_id(result_ctx)
    async with result_ctx.session_factory() as session:
        proposal_version = await BriefingService(
            session=session
        ).persist_initial_proposal(
            briefing_id=briefing_id,
            payload=proposal,
        )
        return proposal_version.id


async def persist_feedback_revision_result(
    result_ctx: JobResultContext,
    revision: FeedbackRevisionOutput,
) -> uuid.UUID:
    """Transiciona `vN -> REJECTED` e persiste `vN+1 (DRAFT)` ao concluir `FEEDBACK_REVISION`."""
    briefing_id = _resolve_briefing_id(result_ctx)
    feedback = FeedbackInput.model_validate(result_ctx.payload["feedback"])
    async with result_ctx.session_factory() as session:
        proposal_version = await BriefingService(
            session=session
        ).persist_feedback_revision(
            briefing_id=briefing_id,
            expected_version_number=feedback.previous_version_number,
            user_feedback=feedback.user_feedback,
            revision=revision,
        )
        return proposal_version.id


async def on_startup(ctx: dict[str, Any]) -> None:
    """Inicializa Engine async do Postgres, Redis, LockManager, Motor de IA e hooks de persistência."""
    settings: Settings = ctx.get("settings") or get_settings()
    engine = create_db_engine(settings.database_url, echo=settings.app_debug)
    session_factory = create_session_factory(engine)
    redis = create_redis_client(settings.redis_url)
    lock_manager = RedisJobLockManager(
        redis,
        default_ttl_seconds=settings.job_lock_ttl_seconds,
    )
    learning_engine: LearningEnginePort = ctx.get(
        "learning_engine"
    ) or FakeLearningEngineAdapter(
        step_delay_seconds=settings.ai_engine_step_delay_seconds,
    )

    ctx["settings"] = settings
    ctx["db_engine"] = engine
    ctx["session_factory"] = session_factory
    ctx["redis"] = redis
    ctx["lock_manager"] = lock_manager
    ctx["learning_engine"] = learning_engine
    ctx.setdefault("on_initial_proposal_result", persist_initial_proposal_result)
    ctx.setdefault("on_feedback_revision_result", persist_feedback_revision_result)


async def on_shutdown(ctx: dict[str, Any]) -> None:
    """Fecha cliente Redis e pool de conexões do PostgreSQL ao encerrar o worker ARQ."""
    redis = ctx.get("redis")
    if redis is not None:
        await close_redis_client(redis)
    engine = ctx.get("db_engine")
    if engine is not None:
        await engine.dispose()


class WorkerSettings:
    """Configuração padrão lida pelo CLI do ARQ para iniciar o worker de background."""

    _settings = get_settings()

    functions = [
        run_initial_proposal_job,
        run_feedback_revision_job,
        run_synthesize_path_job,
    ]
    on_startup = on_startup
    on_shutdown = on_shutdown
    redis_settings = _settings.arq_redis_settings
    job_timeout = _settings.arq_job_timeout_seconds
    # Falhas irrecuperáveis marcam JobRun como FAILED e liberam o lock; o cliente decide se re-tenta.
    max_tries = 1
