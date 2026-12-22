from collections.abc import AsyncIterator

from arq.connections import ArqRedis
from fastapi import Depends, HTTPException, Request, status
from redis.asyncio import Redis
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from product.application.auth_service import AuthService
from product.application.briefing_service import BriefingService
from product.application.learning_path_service import LearningPathService
from product.config import Settings
from product.domain.auth import UnauthenticatedError
from product.infrastructure.db.models.user import User
from product.infrastructure.jobs import JobDispatcher, RedisJobLockManager
from product.infrastructure.security import RedisRateLimiter, RedisSessionStore


def get_app_settings(request: Request) -> Settings:
    """Dependência FastAPI que expõe o Settings vinculado à instância da aplicação."""
    return request.app.state.settings


async def get_db_session(request: Request) -> AsyncIterator[AsyncSession]:
    """Dependência FastAPI que abre uma AsyncSession por requisição e fecha ao final."""
    session_factory: async_sessionmaker[AsyncSession] = request.app.state.session_factory
    async with session_factory() as session:
        yield session


def get_redis(request: Request) -> Redis:
    """Dependência FastAPI que expõe o cliente Redis gerenciado pelo lifespan."""
    return request.app.state.redis


def get_arq_pool(request: Request) -> ArqRedis:
    """Dependência FastAPI que expõe o pool ARQ para enfileiramento de jobs."""
    return request.app.state.arq_pool


def get_job_lock_manager(
    redis: Redis = Depends(get_redis),
    settings: Settings = Depends(get_app_settings),
) -> RedisJobLockManager:
    """Fornece o gerenciador de locks distribuídos de jobs configurado com o TTL padrão."""
    return RedisJobLockManager(
        redis=redis,
        default_ttl_seconds=settings.job_lock_ttl_seconds,
    )


def get_job_dispatcher(
    session: AsyncSession = Depends(get_db_session),
    lock_manager: RedisJobLockManager = Depends(get_job_lock_manager),
    arq_pool: ArqRedis = Depends(get_arq_pool),
) -> JobDispatcher:
    """Fornece o `JobDispatcher` para enfileiramento não-bloqueante de jobs assíncronos."""
    return JobDispatcher(
        session=session,
        lock_manager=lock_manager,
        arq_pool=arq_pool,
    )


def get_briefing_service(
    session: AsyncSession = Depends(get_db_session),
    dispatcher: JobDispatcher = Depends(get_job_dispatcher),
) -> BriefingService:
    """Monta o serviço de aplicação `BriefingService` para a requisição atual."""
    return BriefingService(
        session=session,
        dispatcher=dispatcher,
    )


def get_learning_path_service(
    session: AsyncSession = Depends(get_db_session),
) -> LearningPathService:
    """Monta o serviço de aplicação `LearningPathService` para a requisição atual."""
    return LearningPathService(session=session)


def get_session_store(
    redis: Redis = Depends(get_redis),
    settings: Settings = Depends(get_app_settings),
) -> RedisSessionStore:
    """Fornece o gerenciador de sessões no Redis configurado com o TTL da aplicação."""
    return RedisSessionStore(
        redis=redis,
        default_ttl_seconds=settings.session_ttl_seconds,
    )


def get_rate_limiter(
    redis: Redis = Depends(get_redis),
    settings: Settings = Depends(get_app_settings),
) -> RedisRateLimiter:
    """Fornece o rate limiter de autenticação configurado com janela e limite do Settings."""
    return RedisRateLimiter(
        redis=redis,
        max_attempts=settings.auth_rate_limit_max_attempts,
        window_seconds=settings.auth_rate_limit_window_seconds,
    )


def get_auth_service(
    session: AsyncSession = Depends(get_db_session),
    session_store: RedisSessionStore = Depends(get_session_store),
    rate_limiter: RedisRateLimiter = Depends(get_rate_limiter),
) -> AuthService:
    """Monta o serviço de aplicação `AuthService` para a requisição atual."""
    return AuthService(
        session=session,
        session_store=session_store,
        rate_limiter=rate_limiter,
    )


async def get_current_user(
    request: Request,
    auth_service: AuthService = Depends(get_auth_service),
    settings: Settings = Depends(get_app_settings),
) -> User:
    """Valida o cookie HttpOnly de sessão no Redis e retorna o usuário autenticado."""
    raw_token = request.cookies.get(settings.session_cookie_name)
    try:
        return await auth_service.get_authenticated_user(raw_token=raw_token)
    except UnauthenticatedError as exc:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail=str(exc),
        ) from exc
