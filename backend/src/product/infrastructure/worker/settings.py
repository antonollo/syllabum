"""ARQ worker composition root (`arq product.infrastructure.worker.settings.WorkerSettings`)."""

from __future__ import annotations

from typing import Any

from ai_engine import FakeLearningEngineAdapter
from contracts import LearningEnginePort
from product.config import Settings, get_settings
from product.infrastructure.db.session import create_db_engine, create_session_factory
from product.infrastructure.jobs.locks import RedisJobLockManager
from product.infrastructure.redis import close_redis_client, create_redis_client
from product.infrastructure.worker.tasks import (
    run_feedback_revision_job,
    run_initial_proposal_job,
    run_synthesize_path_job,
)


async def on_startup(ctx: dict[str, Any]) -> None:
    """Inicializa Engine async do Postgres, Redis, LockManager e `LearningEnginePort` no worker."""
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
