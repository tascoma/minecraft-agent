from collections.abc import AsyncGenerator
from contextlib import asynccontextmanager

import uvicorn
from fastapi import FastAPI

from app.agents.models import load_default_models
from app.core.config import get_settings
from app.core.errors import register_error_handlers
from app.core.logging import setup_logging
from app.core.tracing import flush_tracing, is_health_check, setup_tracing
from app.routes.chat import router as chat_router

settings = get_settings()
setup_tracing(settings)


@asynccontextmanager
async def lifespan(_: FastAPI) -> AsyncGenerator[None]:
    # Runs in the server worker only, so the reloader process doesn't also open the log file.
    setup_logging()
    load_default_models()  # before the first message, so it doesn't wait for the provider library to load
    yield
    await flush_tracing(settings)


app = FastAPI(
    title=settings.app_name,
    lifespan=lifespan,
    # FastAPI traces requests by itself. Its logs repeat error messages, so they stay out of Logfire.
    telemetry={'exclude': is_health_check, 'logs': False},
)
register_error_handlers(app)
app.include_router(chat_router)


@app.get('/health')
async def health() -> dict[str, str]:
    return {'status': 'ok'}


if __name__ == '__main__':
    uvicorn.run('app.main:app', host=settings.host, port=settings.port, reload=settings.reload)
