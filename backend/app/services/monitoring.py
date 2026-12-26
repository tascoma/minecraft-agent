"""What the dashboard shows: the bot's live status, run history and costs, performance, and logs."""

import re
import statistics
import time
from collections import Counter
from collections.abc import Iterable, Sequence
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Literal

from sqlalchemy import Row, delete, select, union
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.logging import LOG_DIR
from app.models import ChestRow, EventRow, NoteRow, PerfRow, PlaceRow, RunRow
from app.schemas.monitoring import (
    BotReport,
    BotStatus,
    LogLine,
    PerfReport,
    PerfSample,
    Run,
    RunBucket,
    RunStats,
    ToolCount,
)
from app.services import chat as chat_service

Range = Literal['24h', '7d', '30d']
HOURS = {'24h': 24, '7d': 7 * 24, '30d': 30 * 24}

# --- Live status ------------------------------------------------------------
# The bot reports every 2 seconds; after this long without one it isn't running.
OFFLINE_AFTER_S = 10


class LiveStatus:
    """The bot's latest report. In memory only: it is out of date seconds later."""

    def __init__(self, clock=time.time) -> None:
        self._clock = clock
        self.report: BotReport | None = None
        self.seen_at: float | None = None

    def update(self, report: BotReport) -> None:
        self.report = report
        self.seen_at = self._clock()

    def current(self) -> BotStatus:
        if self.report is None or self._clock() - self.seen_at > OFFLINE_AFTER_S:
            state = 'offline'
        else:
            state = 'online' if self.report.player else 'connecting'
        budget = chat_service.budget
        return BotStatus(
            state=state,
            seen_at=self.seen_at,
            report=self.report,
            spent_this_hour=budget.spent(),
            budget_per_hour=max(0, budget.dollars_per_hour),
        )


live = LiveStatus()


async def worlds(db: AsyncSession) -> list[str]:
    """Every world with something saved, by name."""
    tables = (PlaceRow, ChestRow, NoteRow, EventRow)
    return sorted(await db.scalars(union(*(select(t.world_id) for t in tables))))


# --- Runs and costs -----------------------------------------------------------
# Answered without calling Claude.
FREE_KINDS = ('fast', 'small_talk', 'over_budget')


def since(range_: Range) -> datetime:
    return datetime.now(UTC) - timedelta(hours=HOURS[range_])


async def recent_runs(db: AsyncSession, range_: Range, limit: int) -> list[Run]:
    """Newest first."""
    rows = await db.scalars(select(RunRow).where(RunRow.at >= since(range_)).order_by(RunRow.at.desc()).limit(limit))
    return [Run(**{f: getattr(r, f) for f in Run.model_fields if f != 'at'}, at=r.at.timestamp()) for r in rows]


def bucket_start(at: datetime, bucket: Literal['hour', 'day']) -> datetime:
    """The hour or day (in this computer's time zone) that `at` falls in."""
    start = at.astimezone().replace(minute=0, second=0, microsecond=0)
    # Without the fixed offset, so midnight is right on both sides of a clock change.
    return start if bucket == 'hour' else start.replace(hour=0, tzinfo=None).astimezone()


def summarize(at: float, rows: Sequence[Row]) -> RunBucket:
    agent = [r for r in rows if r.kind not in FREE_KINDS]
    return RunBucket(
        at=at,
        agent_runs=len(agent),
        free_runs=len(rows) - len(agent),
        errors=sum(r.kind == 'error' for r in rows),
        cost=sum(r.cost for r in rows),
        median_seconds=statistics.median(r.seconds for r in agent) if agent else None,
    )


async def run_stats(db: AsyncSession, range_: Range) -> RunStats:
    """Totals, and one bucket per hour (24h) or day, including the ones without any runs."""
    bucket: Literal['hour', 'day'] = 'hour' if range_ == '24h' else 'day'
    start = since(range_)
    # Only the columns that are added up: a month of messages and replies would be slow to load.
    columns = (RunRow.at, RunRow.kind, RunRow.cost, RunRow.seconds, RunRow.input_tokens, RunRow.cached_tokens, RunRow.tools)
    rows = (await db.execute(select(*columns).where(RunRow.at >= start))).all()
    grouped: dict[float, list[Row]] = {}
    step = timedelta(hours=1) if bucket == 'hour' else timedelta(days=1)
    at, now = start, datetime.now(UTC)
    while at < now:
        grouped[bucket_start(at, bucket).timestamp()] = []
        at += step
    grouped.setdefault(bucket_start(now, bucket).timestamp(), [])
    for row in rows:
        grouped.setdefault(bucket_start(row.at, bucket).timestamp(), []).append(row)
    input_tokens = sum(r.input_tokens for r in rows)
    return RunStats(
        bucket=bucket,
        total=summarize(start.timestamp(), rows),
        cache_hit_rate=sum(r.cached_tokens for r in rows) / input_tokens if input_tokens else None,
        buckets=[summarize(at, group) for at, group in sorted(grouped.items())],
        tools=[ToolCount(name=n, count=c) for n, c in Counter(t for r in rows for t in r.tools).most_common()],
    )


# --- Bot performance ------------------------------------------------------------
KEEP_PERF = timedelta(days=30)


async def save_perf(db: AsyncSession, report: PerfReport) -> None:
    now = datetime.now(UTC)
    await db.execute(delete(PerfRow).where(PerfRow.at < now - KEEP_PERF))
    db.add(PerfRow(at=now, **report.model_dump()))
    await db.commit()


async def perf_samples(db: AsyncSession, range_: Range) -> list[PerfSample]:
    """Oldest first."""
    rows = await db.scalars(select(PerfRow).where(PerfRow.at >= since(range_)).order_by(PerfRow.at))
    return [
        PerfSample(at=r.at.timestamp(), **{f: getattr(r, f) for f in PerfReport.model_fields}) for r in rows
    ]


# --- Logs -------------------------------------------------------------------------
# How much of the end of each file is read.
TAIL_BYTES = 1_000_000
# "2026-12-17 19:51:29,100 INFO app.run: ..." (local time) or "2026-12-26T19:04:25.800Z INFO bot: ...".
LOG_LINE = re.compile(r'^(\d{4}-\d\d-\d\d[ T]\d\d:\d\d:\d\d[.,]\d{3}Z?) (\w+) ([\w.]+): (.*)$')


def parse_log(source: Literal['agent', 'bot'], lines: Iterable[str]) -> list[LogLine]:
    """Lines that don't start with a time (stack traces) belong to the one before."""
    parsed: list[LogLine] = []
    for line in lines:
        if match := LOG_LINE.match(line):
            at, level, name, text = match.groups()
            when = datetime.fromisoformat(at.replace(',', '.')).timestamp()
            parsed.append(LogLine(at=when, source=source, level=level, logger='' if source == 'bot' else name, text=text))
        elif parsed:
            parsed[-1].text += f'\n{line}'
    return parsed


def tail(path: Path) -> list[str]:
    if not path.exists():
        return []
    with path.open('rb') as file:
        size = file.seek(0, 2)
        file.seek(max(0, size - TAIL_BYTES))
        return file.read().decode('utf-8', errors='replace').splitlines()


def recent_logs(source: Literal['all', 'agent', 'bot'], problems_only: bool, search: str, limit: int) -> list[LogLine]:
    """The newest matching log lines, newest first."""
    lines = [
        line
        for name in ('agent', 'bot')
        if source in ('all', name)
        for line in parse_log(name, tail(LOG_DIR / f'{name}.log'))
    ]
    if problems_only:
        lines = [line for line in lines if line.level in ('WARN', 'WARNING', 'ERROR', 'CRITICAL')]
    if search:
        lines = [line for line in lines if search.lower() in line.text.lower()]
    return sorted(lines, key=lambda line: line.at, reverse=True)[:limit]
