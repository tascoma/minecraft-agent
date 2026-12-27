"""HTTP endpoints for the bot. Each one hands its work to a service."""
from fastapi import APIRouter

from app.dependencies.db import DbSession, Sessions
from app.dependencies.runs import Runs
from app.dependencies.world import WorldId
from app.schemas.chat import ChatRequest, ChatResponse, EventReport, ProtectedSpot
from app.schemas.world import Chest
from app.services import chat as chat_service
from app.services import chests as chests_service
from app.services import places as places_service

router = APIRouter()


@router.post('/chat')
async def chat(request: ChatRequest, sessions: Sessions, runs: Runs) -> ChatResponse:
    """A player's chat message; the reply and any actions for the bot to carry out."""
    return await chat_service.handle_chat(request, sessions, runs)


@router.post('/events')
async def record_event(report: EventReport, world_id: WorldId, sessions: Sessions, runs: Runs) -> ChatResponse:
    """The bot reports something that happened (a job finished, it died, it changed dimension). It goes in
    the journal, and the agent may get a turn to react (see `chat_service.handle_event`)."""
    return await chat_service.handle_event(report, world_id, sessions, runs)


@router.get('/places')
async def places(world_id: WorldId, db: DbSession) -> list[ProtectedSpot]:
    """Saved places of one world, fetched by the bot when it joins so its no-digging zones are right from the start."""
    return await places_service.protected_spots(db, world_id)


@router.get('/chests')
async def chests(world_id: WorldId, db: DbSession) -> list[Chest]:
    """Every chest the bot remembers in a world, fetched when it joins so it knows where things are."""
    return await chests_service.list_chests(db, world_id)


@router.post('/chests')
async def save_chest(chest: Chest, world_id: WorldId, db: DbSession) -> None:
    """The bot reports a chest's contents each time it opens one."""
    await chests_service.save_chest(db, world_id, chest)


@router.delete('/chests')
async def forget_chest(x: int, y: int, z: int, dimension: str, world_id: WorldId, db: DbSession) -> None:
    """The bot found a chest it remembered gone (broken, or never there again)."""
    await chests_service.remove_chest(db, world_id, x, y, z, dimension)
