"""The model the agent uses, and how to turn a model name into a pydantic-ai model.

Every model goes through Pydantic AI Gateway, where one key covers Anthropic, OpenAI,
Google and others. Names look like `gateway/<provider>:<model>`.
"""

import logging
from functools import lru_cache
from typing import Any

from pydantic_ai.models import Model, infer_model
from pydantic_ai.providers import Provider
from pydantic_ai.providers.gateway import gateway_provider

from app.core.config import get_settings

logger = logging.getLogger(__name__)

GATEWAY_PREFIX = 'gateway/'

# The companion's model; change the name to upgrade it. It has to stay an Anthropic model: the
# agent's prompt caching and effort settings (app/agents/agent.py) are Anthropic settings, and any
# other provider ignores them without an error. The budget prices runs by this name
# (app/services/budget.py), so add a price there when you change it.
AGENT_MODEL = 'gateway/anthropic:claude-haiku-5-5'


class ModelConfigError(Exception):
    """The gateway key is missing, or a model name doesn't go through the gateway."""


def _provider(name: str) -> Provider[Any]:
    if not name.startswith(GATEWAY_PREFIX):
        raise ModelConfigError(f"Use 'gateway/{name}:<model>' instead of '{name}:<model>'")
    # Passed in explicitly: pydantic-ai would look in os.environ, which doesn't include
    # values from backend/.env.
    settings = get_settings()
    api_key = settings.pydantic_ai_gateway_api_key
    if not api_key:  # unset or blank
        raise ModelConfigError('PYDANTIC_AI_GATEWAY_API_KEY is not set')
    provider = name.removeprefix(GATEWAY_PREFIX)
    # Without a route of our own, the gateway uses its default one for the provider.
    route = settings.gateway_routes.get(provider)
    return gateway_provider(provider, api_key=api_key, route=route)


@lru_cache
def get_model(name: str) -> Model:
    """The model for a name such as `gateway/anthropic:<model>`. Cached to reuse connections."""
    return infer_model(name, provider_factory=_provider)


def load_default_models() -> None:
    """Build the agent's model at startup. The first use imports the provider's library, which
    takes a few seconds and would otherwise hold up the first chat message."""
    try:
        get_model(AGENT_MODEL)
    except ModelConfigError as exc:
        logger.warning('models not loaded: %s', exc)
    except Exception:
        logger.exception('models not loaded')  # the app still starts; a chat tries again
    else:
        logger.info('models loaded')
