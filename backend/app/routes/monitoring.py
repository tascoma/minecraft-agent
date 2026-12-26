"""The bot's reports about itself, and the dashboard's read-only API under /api."""

from typing import Annotated, Literal

from fastapi import APIRouter, Query

from app.dependencies.db import DbSession
from app.dependencies.monitoring import Live
from app.dependencies.world import WorldId
from app.schemas.monitoring import BotReport, BotStatus, LogLine, PerfReport, PerfSample, Run, RunStats
from app.schemas.world import Chest, Event, Note, Place
from app.services import chests as chests_service
from app.services import journal, monitoring
from app.services import places as places_service
from app.services.monitoring import Range

bot_router = APIRouter(tags=['bot'])
router = APIRouter(prefix='/api', tags=['dashboard'])

Limit = Annotated[int, Query(ge=1, le=1000)]


@bot_router.post('/status')
async def report_status(report: BotReport, live: Live) -> None:
    """The bot's state, every couple of seconds."""
    live.update(report)


@bot_router.post('/perf')
async def report_perf(report: PerfReport, db: DbSession) -> None:
    """How much time the bot's periodic work takes, every five minutes."""
    await monitoring.save_perf(db, report)


@router.get('/status')
async def status(live: Live) -> BotStatus:
    return live.current()


@router.get('/worlds')
async def worlds(db: DbSession) -> list[str]:
    return await monitoring.worlds(db)


@router.get('/runs')
async def runs(db: DbSession, range: Range = '24h', limit: Limit = 200) -> list[Run]:
    return await monitoring.recent_runs(db, range, limit)


@router.get('/stats')
async def stats(db: DbSession, range: Range = '24h') -> RunStats:
    return await monitoring.run_stats(db, range)


@router.get('/perf')
async def perf(db: DbSession, range: Range = '24h') -> list[PerfSample]:
    return await monitoring.perf_samples(db, range)


# A plain `def`, so FastAPI runs it in a thread: it reads files.
@router.get('/logs')
def logs(
    source: Literal['all', 'agent', 'bot'] = 'all', problems: bool = False, search: str = '', limit: Limit = 300
) -> list[LogLine]:
    return monitoring.recent_logs(source, problems, search, limit)


@router.get('/events')
async def events(world_id: WorldId, db: DbSession, limit: Limit = 100) -> list[Event]:
    """Newest first."""
    return await journal.list_events(db, world_id, limit)


@router.get('/notes')
async def notes(world_id: WorldId, db: DbSession) -> list[Note]:
    return await journal.list_notes(db, world_id)


@router.get('/places')
async def places(world_id: WorldId, db: DbSession) -> list[Place]:
    return await places_service.list_places(db, world_id)


@router.get('/chests')
async def chests(world_id: WorldId, db: DbSession) -> list[Chest]:
    return await chests_service.list_chests(db, world_id)
