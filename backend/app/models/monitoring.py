"""How the agent and the bot are doing, for the dashboard."""

from datetime import datetime
from typing import Any

from sqlalchemy import String, Text
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base


class RunRow(Base):
    """One message or event handled, with what it cost: the same numbers as a `run {json}` log line."""

    __tablename__ = 'agent_runs'

    id: Mapped[int] = mapped_column(primary_key=True)
    at: Mapped[datetime] = mapped_column(index=True)
    # See KINDS in app/services/runlog.py.
    kind: Mapped[str] = mapped_column(String(20))
    world_id: Mapped[str | None] = mapped_column(String(200))
    username: Mapped[str] = mapped_column(String(100))
    # What was asked, what the bot said, and why it failed. Empty for runs imported from old logs.
    message: Mapped[str | None] = mapped_column(Text)
    reply: Mapped[str | None] = mapped_column(Text)
    error: Mapped[str | None] = mapped_column(Text)
    model: Mapped[str] = mapped_column(String(200))
    effort: Mapped[str | None] = mapped_column(String(20))
    seconds: Mapped[float]
    input_tokens: Mapped[int]
    cached_tokens: Mapped[int]
    cache_write_tokens: Mapped[int]
    output_tokens: Mapped[int]
    requests: Mapped[int]
    # US dollars.
    cost: Mapped[float]
    # Names of the tools called, in order.
    tools: Mapped[list[str]] = mapped_column(JSONB)


class PerfRow(Base):
    """One performance report from the bot (see bot/core/perf.js), every five minutes."""

    __tablename__ = 'perf_samples'

    id: Mapped[int] = mapped_column(primary_key=True)
    at: Mapped[datetime] = mapped_column(index=True)
    window_ms: Mapped[float]
    # How late the bot's event loop runs.
    lag_p50_ms: Mapped[float]
    lag_p99_ms: Mapped[float]
    lag_max_ms: Mapped[float]
    memory_mb: Mapped[float]
    # Each timed handler: name, calls, avg_ms, max_ms, core_percent.
    handlers: Mapped[list[dict[str, Any]]] = mapped_column(JSONB)
