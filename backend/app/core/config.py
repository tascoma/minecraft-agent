from functools import lru_cache
from pathlib import Path

from pydantic import SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict

REPO_ROOT = Path(__file__).resolve().parents[3]
BACKEND_DIR = REPO_ROOT / 'backend'


class Settings(BaseSettings):
    """App settings, read from environment variables and backend/.env."""

    model_config = SettingsConfigDict(
        env_file=BACKEND_DIR / '.env',
        env_file_encoding='utf-8',
        extra='ignore',
    )

    app_name: str = 'minecraft-agent'
    log_level: str = 'INFO'

    # Used by `python -m app.main`. The bot's BACKEND_URL has to match.
    host: str = '127.0.0.1'
    port: int = 8000
    reload: bool = False  # set RELOAD=true in .env to restart on code changes

    # Pydantic AI Gateway key, for the model in app/agents/models.py.
    pydantic_ai_gateway_api_key: SecretStr | None = None
    # Gateway routes for providers that use our own key (BYOK), as JSON: {"<provider>": "<route>"}.
    # The provider is spelled as in app/agents/models.py. Any other uses the built-in one.
    gateway_routes: dict[str, str] = {}

    # Logfire write token. Traces of agent runs are sent only when this is set.
    logfire_token: SecretStr | None = None
    logfire_environment: str = 'development'

    # The bot's Minecraft name (the same MC_USERNAME the bot reads). "Claude, stop" counts as "stop".
    mc_username: str = 'Claude'
    # How hard the model thinks: low, medium, high, xhigh or max. Unset uses the model's default
    # (medium on Haiku 5.5). Lower is cheaper and quicker.
    effort: str | None = None
    skills_dir: Path = BACKEND_DIR / 'app' / 'skills'
    # Postgres: saved places, chests, notes, the journal, and run history for the dashboard.
    database_url: str = 'postgresql://localhost:5432/minecraft_agent'

    # Most Claude may cost in any hour, in US dollars; past it the bot only handles stay, follow and
    # come by itself until the hour's spend drops. 0 turns the limit off.
    budget_dollars_per_hour: float = 0.5
    # Let the agent speak up by itself when a job fails or the bot dies (costs tokens), at most once
    # every react_min_gap_s seconds.
    react_to_events: bool = False
    react_min_gap_s: float = 120


@lru_cache
def get_settings() -> Settings:
    return Settings()
