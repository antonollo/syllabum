from sqlalchemy import text
from sqlalchemy.ext.asyncio import (
    AsyncEngine,
    AsyncSession,
    async_sessionmaker,
    create_async_engine,
)


def create_db_engine(
    database_url: str,
    *,
    echo: bool = False,
    pool_size: int = 5,
    max_overflow: int = 10,
) -> AsyncEngine:
    """Cria o AsyncEngine que gerencia o pool de conexões com o PostgreSQL.

    - pool_size: conexões mantidas aquecidas no pool.
    - max_overflow: conexões extras temporárias permitidas em picos de tráfego.
    - pool_pre_ping: valida a conexão antes de entregá-la, evitando erros se o banco reiniciou.
    """
    return create_async_engine(
        database_url,
        echo=echo,
        pool_pre_ping=True,
        pool_size=pool_size,
        max_overflow=max_overflow,
    )


def create_session_factory(engine: AsyncEngine) -> async_sessionmaker[AsyncSession]:
    """Cria a fábrica de AsyncSessions vinculada ao AsyncEngine informado.

    expire_on_commit=False mantém os atributos já carregados disponíveis em memória
    após commit(), evitando lazy loads implícitos que falham em modo async.
    """
    return async_sessionmaker(
        bind=engine,
        class_=AsyncSession,
        expire_on_commit=False,
        autoflush=False,
    )


async def check_db_connection(engine: AsyncEngine) -> bool:
    """Executa uma consulta mínima (`SELECT 1`) para confirmar conectividade com o PostgreSQL."""
    async with engine.connect() as connection:
        result = await connection.execute(text("SELECT 1"))
        return result.scalar_one() == 1
