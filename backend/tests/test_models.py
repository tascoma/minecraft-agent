import pytest
from pydantic import SecretStr
from pydantic_ai.models.anthropic import AnthropicModel

from app.agents import models
from app.agents.agent import agent, agent_model
from app.agents.models import AGENT_MODEL, ModelConfigError, get_model
from app.core.config import Settings


@pytest.fixture
def gateway_settings(monkeypatch):
    """Swap the settings the models read, and forget models built with the old ones."""

    def use(**values):
        monkeypatch.setattr(models, 'get_settings', lambda: Settings(**values))
        get_model.cache_clear()

    yield use
    get_model.cache_clear()


def test_the_agent_model_goes_through_the_gateway():
    model = agent_model()
    assert AGENT_MODEL.startswith('gateway/')
    assert 'gateway' in model.base_url


def test_the_agent_model_is_an_anthropic_model():
    """The agent's prompt caching and effort are Anthropic settings. Any other model class drops them
    without an error, and every message would cost about ten times as much input."""
    assert isinstance(agent_model(), AnthropicModel)
    assert agent.model is None, 'the model is chosen per run, through the gateway'
    settings = agent.model_settings or {}
    assert settings.get('anthropic_cache_tool_definitions') == '1h'
    assert settings.get('anthropic_cache_instructions') is True
    assert settings.get('anthropic_cache') is True


def test_a_missing_gateway_key_is_a_config_error(gateway_settings):
    gateway_settings(pydantic_ai_gateway_api_key=None)
    with pytest.raises(ModelConfigError, match='PYDANTIC_AI_GATEWAY_API_KEY'):
        get_model(AGENT_MODEL)
    gateway_settings(pydantic_ai_gateway_api_key=SecretStr(''))
    with pytest.raises(ModelConfigError):
        get_model(AGENT_MODEL)


def test_models_must_go_through_the_gateway(gateway_settings):
    gateway_settings(pydantic_ai_gateway_api_key=SecretStr('pylf_v1_us_test'))
    with pytest.raises(ModelConfigError, match='gateway/anthropic'):
        get_model('anthropic:claude-haiku-5-5')


def test_a_gateway_route_is_used_when_set(gateway_settings):
    gateway_settings(pydantic_ai_gateway_api_key=SecretStr('pylf_v1_us_test'), gateway_routes={'anthropic': 'my-route'})
    assert 'my-route' in get_model(AGENT_MODEL).base_url
