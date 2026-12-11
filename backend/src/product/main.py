from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import FastAPI

from product.api.routes.health import router as health_router
from product.config import Settings, get_settings
from product.infrastructure.db.session import create_db_engine, create_session_factory
from product.infrastructure.redis import close_redis_client, create_redis_client


def create_app(settings: Settings | None = None) -> FastAPI:
    """Composition root for the Syllabum HTTP API."""
    resolved_settings = settings or get_settings()

    @asynccontextmanager
    async def lifespan(app: FastAPI) -> AsyncIterator[None]:
        engine = create_db_engine(
            resolved_settings.database_url,
            echo=resolved_settings.app_debug,
        )
        session_factory = create_session_factory(engine)
        redis_client = create_redis_client(resolved_settings.redis_url)

        app.state.settings = resolved_settings
        app.state.db_engine = engine
        app.state.session_factory = session_factory
        app.state.redis = redis_client
        try:
            yield
        finally:
            await close_redis_client(redis_client)
            await engine.dispose()

    app = FastAPI(
        title="Syllabum API",
        version="0.1.0",
        debug=resolved_settings.app_debug,
        lifespan=lifespan,
    )
    app.include_router(health_router)
    return app


app = create_app()
