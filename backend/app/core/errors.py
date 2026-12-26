"""Turns failures into short messages the bot can say in Minecraft chat.

Error responses are JSON `{"error": "<message>"}`; the bot shows `error` to the player.
"""

import logging

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from pydantic_ai.exceptions import (
    ModelAPIError,
    ModelAuthenticationError,
    ModelConnectionError,
    ModelHTTPError,
    ModelNotFoundError,
    ModelQuotaExceededError,
    ModelRateLimitError,
    ModelRequestTimeout,
    ModelServerError,
    ModelUnavailableError,
    UnexpectedModelBehavior,
    UsageLimitExceeded,
)
from sqlalchemy.exc import OperationalError, ProgrammingError

from app.agents.models import ModelConfigError

logger = logging.getLogger(__name__)


def describe_error(exc: Exception) -> tuple[int, str]:
    """HTTP status and chat message for an exception. Messages must fit in one chat line."""
    match exc:
        case OperationalError():
            return 503, "I can't reach my database. Is Postgres running?"
        case ProgrammingError():  # most often a table that isn't there yet
            return 500, 'My database is not set up. Run "uv run alembic upgrade head" in backend/.'
        # pydantic-ai sorts provider errors into these classes; the plain status checks below catch the rest.
        case ModelConfigError():
            return 502, 'My AI gateway is not set up. Check PYDANTIC_AI_GATEWAY_API_KEY in backend/.env.'
        case ModelAuthenticationError() | ModelHTTPError(status_code=401 | 403):
            return 502, 'My AI gateway key was rejected. Check PYDANTIC_AI_GATEWAY_API_KEY in backend/.env.'
        case ModelQuotaExceededError() | ModelHTTPError(status_code=402):
            return 502, 'The AI gateway is out of credits or over its spending limit.'
        case ModelNotFoundError():
            return 502, 'The gateway does not offer my model. Check AGENT_MODEL in app/agents/models.py.'
        case ModelRateLimitError():
            return 503, 'Claude is rate limiting me. Try again in a moment.'
        case ModelUnavailableError() | ModelServerError():
            return 503, 'Claude is overloaded or down right now. Try again in a moment.'
        case ModelConnectionError() | ModelRequestTimeout():
            return 503, "I can't reach Claude right now. Check the internet connection."
        case ModelHTTPError(status_code=429):
            return 503, 'Claude is rate limiting me. Try again in a moment.'
        case ModelHTTPError(status_code=status) if status >= 500:
            return 503, 'Claude is overloaded or down right now. Try again in a moment.'
        case ModelHTTPError(status_code=status):
            return 502, f'Claude API error {status}. Details are in backend/logs/agent.log.'
        case ModelAPIError():
            return 503, "I can't reach Claude right now. Check the internet connection."
        case UsageLimitExceeded():
            return 500, 'That took me too many steps, so I gave up.'
        case UnexpectedModelBehavior():
            return 500, "I got confused by Claude's answer. Try asking another way."
        case RequestValidationError():
            return 422, "My backend didn't understand the bot's request. Are the bot and backend out of sync?"
        case _:
            return 500, 'Something went wrong in my backend. Details are in backend/logs/agent.log.'


async def handle_error(request: Request, exc: Exception) -> JSONResponse:
    status, message = describe_error(exc)
    if isinstance(exc, RequestValidationError):
        logger.warning('invalid request to %s: %s', request.url.path, exc.errors())
    else:
        logger.error('%s failed: %r', request.url.path, exc)
    return JSONResponse(status_code=status, content={'error': message})


def register_error_handlers(app: FastAPI) -> None:
    app.add_exception_handler(RequestValidationError, handle_error)
    app.add_exception_handler(Exception, handle_error)
