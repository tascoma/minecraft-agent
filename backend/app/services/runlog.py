"""One record per message or event handled: a log line, and a row for the dashboard."""

import json
import logging
from datetime import UTC, datetime

from pydantic_ai.messages import ModelMessage, ModelResponse, ThinkingPart, ToolCallPart
from pydantic_ai.usage import RunUsage
from sqlalchemy.ext.asyncio import AsyncSession

from app.models import RunRow

logger = logging.getLogger('app.run')

# What started the run. `scripts/token-report.py` groups by this.
KINDS = ('chat', 'event', 'fallback', 'error', 'over_budget', 'fast', 'small_talk')


def log_run(
    runs: list[RunRow],
    kind: str,
    *,
    username: str,
    model: str,
    effort: str | None = None,
    seconds: float = 0.0,
    usage: RunUsage | None = None,
    cost: float = 0.0,
    messages: list[ModelMessage] | None = None,
    world_id: str | None = None,
    message: str | None = None,
    reply: str | None = None,
    error: str | None = None,
) -> None:
    """Write one `run {json}` line per agent run, and add its database row to `runs` (saved once the
    reply is sent, see app/dependencies/runs.py), whether it succeeded, fell back or was never started,
    so the logs can be grepped and summed. Thinking is reported separately from the output tokens,
    which include it. The thinking text itself is empty by default (the model omits it), so only the
    number of thinking parts is counted. What was said goes only to the database: the log has its own lines for it."""
    tools: list[str] = []
    thinking_parts = 0
    for step in messages or []:
        if not isinstance(step, ModelResponse):
            continue
        for part in step.parts:
            if isinstance(part, ToolCallPart):
                tools.append(part.tool_name)
            elif isinstance(part, ThinkingPart):
                thinking_parts += 1
    usage = usage or RunUsage()
    record = {
        'kind': kind,
        'user': username,
        'model': model,
        'effort': effort,
        'seconds': round(seconds, 2),
        'input': usage.input_tokens,
        'cached': usage.cache_read_tokens,
        'cache_writes': usage.cache_write_tokens,
        'cache_writes_1h': usage.details.get('ephemeral_1h_input_tokens', 0),
        'output': usage.output_tokens,
        'requests': usage.requests,
        'cost': round(cost, 6),
        'tools': tools,
        'thinking_parts': thinking_parts,
    }
    logger.info('run %s', json.dumps(record))
    runs.append(run_row(record, at=datetime.now(UTC), world_id=world_id, message=message, reply=reply, error=error))


async def save_runs(db: AsyncSession, runs: list[RunRow]) -> None:
    db.add_all(runs)
    await db.commit()


def run_row(record: dict, **extra) -> RunRow:
    """The database row for a `run {json}` record."""
    return RunRow(
        kind=record['kind'],
        username=record['user'],
        model=record['model'],
        effort=record['effort'],
        seconds=record['seconds'],
        input_tokens=record['input'],
        cached_tokens=record['cached'],
        cache_write_tokens=record['cache_writes'],
        output_tokens=record['output'],
        requests=record['requests'],
        cost=record['cost'],
        tools=record['tools'],
        **extra,
    )
