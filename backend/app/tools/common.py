"""What the tools share: the "no state" answer and saved-place lookups."""
from pydantic_ai import RunContext

from app.agents.deps import ChatDeps
from app.schemas.chat import BotAction
from app.schemas.world import Place
from app.services import places, world

NO_STATE = "You can't sense the world right now."


async def find_place(ctx: RunContext[ChatDeps], name: str) -> Place | str:
    """A saved place in any dimension, or a message listing the ones there are."""
    async with ctx.deps.sessions() as db:
        if saved := await places.get_place(db, ctx.deps.world_id, name):
            return saved
        known = ', '.join(p.name for p in await places.list_places(db, ctx.deps.world_id)) or 'none yet'
    return f'No saved place called "{name}". Saved places: {known}.'


async def saved_spot(ctx: RunContext[ChatDeps], place: str) -> Place | str:
    """A saved place in this dimension, or a message saying why not."""
    saved = await find_place(ctx, place)
    if isinstance(saved, str):
        return saved
    if ctx.deps.state and saved.dimension != ctx.deps.state.dimension:
        return f'{saved.name} is in {world.describe_dimension(saved.dimension)}, not here.'
    return saved


async def at_place(ctx: RunContext[ChatDeps], action: BotAction, place: str | None) -> BotAction | str:
    """Add a saved place's position to an action, or say why not."""
    if not place:
        return action
    saved = await saved_spot(ctx, place)
    if isinstance(saved, str):
        return saved
    return action.model_copy(update={'x': saved.x, 'y': saved.y, 'z': saved.z, 'label': saved.name})
