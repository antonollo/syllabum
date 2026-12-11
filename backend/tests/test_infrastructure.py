from product.config import get_settings
from product.infrastructure.db.session import check_db_connection, create_db_engine
from product.infrastructure.redis import close_redis_client, create_redis_client, ping_redis
from product.main import create_app


async def test_postgres_connection_select_one() -> None:
    settings = get_settings()
    engine = create_db_engine(settings.database_url)
    try:
        assert await check_db_connection(engine) is True
    finally:
        await engine.dispose()


async def test_redis_ping_and_close() -> None:
    settings = get_settings()
    client = create_redis_client(settings.redis_url)
    try:
        assert await ping_redis(client) is True
    finally:
        await close_redis_client(client)


async def test_fastapi_lifespan_initializes_and_cleans_up_resources() -> None:
    app = create_app()

    async with app.router.lifespan_context(app):
        assert hasattr(app.state, "db_engine")
        assert hasattr(app.state, "session_factory")
        assert hasattr(app.state, "redis")

        assert await check_db_connection(app.state.db_engine) is True
        assert await ping_redis(app.state.redis) is True
