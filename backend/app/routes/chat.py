"""HTTP endpoints for the bot. Each one hands its work to a service."""
from fastapi import APIRouter

from app.schemas.chat import ChatRequest, ChatResponse, EventReport, ProtectedSpot
from app.services import chat as chat_service
from app.services.chests import Chest, get_chest_store
from app.services.places import get_place_store, protected_spots

router = APIRouter()


@router.post('/chat')
async def chat(request: ChatRequest) -> ChatResponse:
    """A player's chat message; the reply and any actions for the bot to carry out."""
    return await chat_service.handle_chat(request)


@router.post('/events')
async def record_event(report: EventReport, world: str | None = None) -> ChatResponse:
    """The bot reports something that happened (a job finished, it died, it changed dimension). It goes in
    the journal, and the agent may get a turn to react (see `chat_service.handle_event`)."""
    return await chat_service.handle_event(report, world)


@router.get('/places')
async def places(world: str | None = None) -> list[ProtectedSpot]:
    """Saved places of one world, fetched by the bot when it joins so its no-digging zones are right from the start."""
    return protected_spots(get_place_store(world or None))


@router.get('/chests')
async def chests(world: str | None = None) -> list[Chest]:
    """Every chest the bot remembers in a world, fetched when it joins so it knows where things are."""
    return get_chest_store(world or None).all()


@router.post('/chests')
async def save_chest(chest: Chest, world: str | None = None) -> None:
    """The bot reports a chest's contents each time it opens one."""
    get_chest_store(world or None).save(chest)


@router.delete('/chests')
async def forget_chest(x: int, y: int, z: int, dimension: str, world: str | None = None) -> None:
    """The bot found a chest it remembered gone (broken, or never there again)."""
    get_chest_store(world or None).remove(x, y, z, dimension)
