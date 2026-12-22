from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from arq import create_pool
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from product.api.middleware.csrf import CSRFOriginMiddleware
from product.api.routes.auth import router as auth_router
from product.api.routes.briefings import router as briefings_router
from product.api.routes.health import router as health_router
from product.api.routes.jobs import router as jobs_router
from product.api.routes.learning_paths import router as learning_paths_router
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
        arq_pool = await create_pool(resolved_settings.arq_redis_settings)

        app.state.settings = resolved_settings
        app.state.db_engine = engine
        app.state.session_factory = session_factory
        app.state.redis = redis_client
        app.state.arq_pool = arq_pool
        try:
            yield
        finally:
            await arq_pool.aclose()
            await close_redis_client(redis_client)
            await engine.dispose()

    app = FastAPI(
        title="Syllabum API",
        version="0.1.0",
        debug=resolved_settings.app_debug,
        lifespan=lifespan,
    )

    # Ordem importa no FastAPI/Starlette: o último adicionado executa primeiro na entrada.
    # Assim, CORSMiddleware processa preflights/headers antes do CSRFOriginMiddleware.
    app.add_middleware(
        CSRFOriginMiddleware,
        allowed_origins=resolved_settings.cors_origin_list,
        session_cookie_name=resolved_settings.session_cookie_name,
    )
    app.add_middleware(
        CORSMiddleware,
        allow_origins=resolved_settings.cors_origin_list,
        allow_credentials=True,
        allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE", "OPTIONS"],
        allow_headers=["Content-Type", "Accept"],
    )

    app.include_router(health_router)
    app.include_router(auth_router)
    app.include_router(briefings_router)
    app.include_router(learning_paths_router)
    app.include_router(jobs_router)
    return app


app = create_app()
