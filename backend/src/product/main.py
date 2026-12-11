from fastapi import FastAPI

from product.api.routes.health import router as health_router
from product.config import get_settings


def create_app() -> FastAPI:
    """Composition root for the Syllabum HTTP API."""
    settings = get_settings()
    app = FastAPI(
        title="Syllabum API",
        version="0.1.0",
        debug=settings.app_debug,
    )
    app.include_router(health_router)
    return app


app = create_app()
