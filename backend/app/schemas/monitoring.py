"""What the bot reports about itself, and what the dashboard reads."""

from typing import Literal

from pydantic import BaseModel, ConfigDict

from app.schemas.chat import EntitySighting, Position


class Stack(BaseModel):
    name: str
    count: int
    # Share of the item's uses left, 0 to 1; None for things that don't wear out.
    durability: float | None = None


class CurrentTask(BaseModel):
    description: str
    # e.g. "12/20"; None until the job has made progress.
    progress: str | None = None
    started_at: float


class PlayerStatus(BaseModel):
    """The bot's own state while it is in a world."""

    health: float
    food: int
    level: int = 0
    position: Position
    dimension: str
    time_of_day: int
    raining: bool = False
    thundering: bool = False
    held_item: str | None = None
    # head, torso, legs, feet and off-hand, where something is worn.
    equipment: dict[str, Stack] = {}
    inventory: list[Stack] = []
    free_slots: int = 0
    nearby_entities: list[EntitySighting] = []
    players: list[str] = []
    following: str | None = None
    fighting: str | None = None
    task: CurrentTask | None = None
    # Descriptions of the jobs waiting behind the current one, next first.
    queue: list[str] = []


class BotReport(BaseModel):
    """Posted by the bot every couple of seconds."""

    username: str
    # host:port of the Minecraft server.
    server: str
    world_id: str | None = None
    # None while the bot isn't in a world (the world is closed, or it is reconnecting).
    player: PlayerStatus | None = None


class BotStatus(BaseModel):
    # offline: no report lately, so the bot isn't running. connecting: running, but not in a world.
    state: Literal['online', 'connecting', 'offline']
    # Unix time of the last report, which `report` holds.
    seen_at: float | None = None
    report: BotReport | None = None
    # The agent's rolling hour (see app/services/budget.py). A limit of 0 means none.
    spent_this_hour: float
    budget_per_hour: float


class PerfHandler(BaseModel):
    name: str
    calls: int
    avg_ms: float
    max_ms: float
    core_percent: float


class PerfReport(BaseModel):
    """Posted by the bot every five minutes, and read back by the dashboard."""

    model_config = ConfigDict(from_attributes=True)

    window_ms: float
    lag_p50_ms: float
    lag_p99_ms: float
    lag_max_ms: float
    memory_mb: float
    handlers: list[PerfHandler]


class PerfSample(PerfReport):
    at: float


class Run(BaseModel):
    id: int
    at: float
    kind: str
    username: str
    message: str | None
    reply: str | None
    error: str | None
    model: str
    seconds: float
    input_tokens: int
    cached_tokens: int
    output_tokens: int
    requests: int
    cost: float
    tools: list[str]


class RunBucket(BaseModel):
    """Runs in one hour or day, starting at `at`."""

    at: float
    # Messages answered by the agent, and ones answered without it.
    agent_runs: int = 0
    free_runs: int = 0
    errors: int = 0
    cost: float = 0
    # Of the agent runs; None when there were none.
    median_seconds: float | None = None


class ToolCount(BaseModel):
    name: str
    count: int


class RunStats(BaseModel):
    bucket: Literal['hour', 'day']
    total: RunBucket
    # Share of input tokens read from the prompt cache; None without agent runs.
    cache_hit_rate: float | None
    buckets: list[RunBucket]
    tools: list[ToolCount]


class LogLine(BaseModel):
    at: float
    source: Literal['agent', 'bot']
    level: str
    # The Python logger; empty for the bot.
    logger: str = ''
    text: str
