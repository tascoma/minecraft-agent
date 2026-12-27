import logging
from collections.abc import AsyncGenerator
from contextlib import asynccontextmanager

from fastapi import FastAPI

from app.agents.models import load_default_models
from app.core.config import get_settings
from app.core.errors import register_error_handlers
from app.core.logging import setup_logging
from app.core.tracing import flush_tracing, is_health_check, setup_tracing
from app.databases.session import engine
from app.routes import chat, health, monitoring

settings = get_settings()
setup_tracing(settings)

logger = logging.getLogger(__name__)


@asynccontextmanager
async def lifespan(_app: FastAPI) -> AsyncGenerator[None]:
    # Runs once when the server starts serving, and once when it stops.
    # Logging is set up here, not on import, so the reloader process and the tests don't write to
    # agent.log, which scripts/token-report.py adds up.
    setup_logging(settings.log_level)
    load_default_models()  # before the first message, so it doesn't wait for the provider library to load
    logger.info('%s started', settings.app_name)
    yield
    logger.info('%s shutting down', settings.app_name)
    await engine.dispose()
    await flush_tracing(settings)


app = FastAPI(
    title=settings.app_name,
    lifespan=lifespan,
    # FastAPI traces requests by itself. Its logs repeat error messages, so they stay out of Logfire.
    telemetry={'exclude': is_health_check, 'logs': False},
)
register_error_handlers(app)

app.include_router(health.router)
app.include_router(chat.router)
app.include_router(monitoring.bot_router)
app.include_router(monitoring.router)


if __name__ == '__main__':
    # Lets you start the server with `uv run python -m app.main`.
    import uvicorn

    uvicorn.run(
        'app.main:app',
        host=settings.host,
        port=settings.port,
        reload=settings.reload,
    )
