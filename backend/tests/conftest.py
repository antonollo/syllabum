from collections.abc import AsyncIterator

import pytest
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from product.config import get_settings
from product.infrastructure.db.session import create_db_engine


@pytest.fixture
async def db_session() -> AsyncIterator[AsyncSession]:
    """Fornece uma AsyncSession isolada por teste com ROLLBACK automático via savepoint.

    O código testado roda contra o PostgreSQL real com as migrações aplicadas,
    pode chamar `flush()` e `commit()` normalmente (que viram SAVEPOINTs),
    e ao final do teste toda alteração é desfeita sem deixar lixo no banco.
    """
    settings = get_settings()
    engine = create_db_engine(settings.database_url)
    try:
        async with engine.connect() as connection:
            transaction = await connection.begin()
            session_factory = async_sessionmaker(
                bind=connection,
                class_=AsyncSession,
                expire_on_commit=False,
                join_transaction_mode="create_savepoint",
            )
            async with session_factory() as session:
                yield session
            await transaction.rollback()
    finally:
        await engine.dispose()
