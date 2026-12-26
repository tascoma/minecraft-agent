"""What the tools share: the "no state" answer and saved-place lookups."""
from pydantic_ai import RunContext

from app.agents.deps import ChatDeps
from app.schemas.chat import BotAction
from app.services import world
from app.services.places import Place

NO_STATE = "You can't sense the world right now."


def saved_spot(ctx: RunContext[ChatDeps], place: str) -> Place | str:
    """A saved place in this dimension, or a message saying why not."""
    saved = ctx.deps.places.get(place)
    if not saved:
        known = ', '.join(p.name for p in ctx.deps.places.all()) or 'none yet'
        return f'No saved place called "{place}". Saved places: {known}.'
    if ctx.deps.state and saved.dimension != ctx.deps.state.dimension:
        return f'{saved.name} is in {world.describe_dimension(saved.dimension)}, not here.'
    return saved


def at_place(ctx: RunContext[ChatDeps], action: BotAction, place: str | None) -> BotAction | str:
    """Add a saved place's position to an action, or say why not."""
    if not place:
        return action
    saved = saved_spot(ctx, place)
    if isinstance(saved, str):
        return saved
    return action.model_copy(update={'x': saved.x, 'y': saved.y, 'z': saved.z, 'label': saved.name})
