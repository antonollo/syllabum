from collections.abc import AsyncIterator

from fastapi import Request
from redis.asyncio import Redis
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker


async def get_db_session(request: Request) -> AsyncIterator[AsyncSession]:
    """Dependência FastAPI que abre uma AsyncSession por requisição e fecha ao final."""
    session_factory: async_sessionmaker[AsyncSession] = request.app.state.session_factory
    async with session_factory() as session:
        yield session


def get_redis(request: Request) -> Redis:
    """Dependência FastAPI que expõe o cliente Redis gerenciado pelo lifespan."""
    return request.app.state.redis
