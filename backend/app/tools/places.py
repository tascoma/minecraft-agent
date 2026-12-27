"""Saved places."""
from pydantic_ai import RunContext
from pydantic_ai.exceptions import ModelRetry

from app.agents.deps import ChatDeps
from app.schemas.chat import BotAction
from app.schemas.world import Place
from app.services import places, world
from app.tools.common import NO_STATE, find_place


async def save_place(ctx: RunContext[ChatDeps], name: str) -> str:
    """Remember where the player is standing under a name, like "home" or "mine", to go back later.

    Replaces any place with the same name. Uses your own position if you can't see the player.
    """
    state = ctx.deps.state
    if not state:
        return NO_STATE
    pos, whose = (state.player_position, 'their') if state.player_position else (state.position, 'your')
    place = Place(name=name, x=pos.x, y=pos.y, z=pos.z, dimension=state.dimension)
    async with ctx.deps.sessions() as db:
        await places.save_place(db, ctx.deps.world_id, place)
    return f'Saved "{name}" at {world.format_position(pos)} in {world.describe_dimension(state.dimension)} ({whose} position).'


async def go_to_place(ctx: RunContext[ChatDeps], name: str) -> str:
    """Walk to a saved place and wait there."""
    place = await find_place(ctx, name)
    if isinstance(place, str):
        raise ModelRetry(place)
    if ctx.deps.state and place.dimension != ctx.deps.state.dimension:
        here = world.describe_dimension(ctx.deps.state.dimension)
        raise ModelRetry(f'{place.name} is in {world.describe_dimension(place.dimension)}, but you are in {here}.')
    ctx.deps.actions.append(BotAction(type='goto', x=place.x, y=place.y, z=place.z, label=place.name))
    return f'Walking to {place.name} at ({place.x}, {place.y}, {place.z}).'


async def forget_place(ctx: RunContext[ChatDeps], name: str) -> str:
    """Delete a saved place."""
    async with ctx.deps.sessions() as db:
        removed = await places.remove_place(db, ctx.deps.world_id, name)
    if removed:
        return f'Forgot "{name}".'
    return f'No saved place called "{name}".'
