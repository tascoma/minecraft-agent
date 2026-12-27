"""Placing blocks and building."""
from pydantic_ai import RunContext
from pydantic_ai.exceptions import ModelRetry

from app.agents.deps import ChatDeps
from app.schemas.chat import BotAction
from app.tools.common import at_place, saved_spot


async def build_shelter(ctx: RunContext[ChatDeps], kind: str = 'shelter', material: str | None = None, place: str | None = None) -> str:
    """Build a small building with walls, a roof and a door facing the player.

    kind "shelter" is a quick 3x3 room with 2-high walls (55 blocks), good for getting through a
    night; "hut" is a 5x5 room with 3-high walls (119 blocks). Built where the player is standing,
    or at a saved place. Material is what you have most of unless the player names one ("wood", "cobblestone",
    "dirt"); you gather or craft more if short.
    """
    action = BotAction(type='build', target='hut' if 'hut' in kind or 'house' in kind else 'shelter', item=material,
                       username=ctx.deps.username)
    if place:
        saved = await saved_spot(ctx, place)
        if isinstance(saved, str):
            raise ModelRetry(saved)
        action = action.model_copy(update={'x': saved.x, 'y': saved.y, 'z': saved.z, 'label': saved.name})
    elif state := ctx.deps.state:
        # "Here" is where the player is; the bot's own spot if it can't see them.
        pos = state.player_position or state.position
        action = action.model_copy(update={'x': pos.x, 'y': pos.y, 'z': pos.z})
    ctx.deps.actions.append(action)
    return f'Started building a {action.target}. The bot will report how it goes, so do not claim it is built.'


async def place_block(ctx: RunContext[ChatDeps], item: str, place: str | None = None,
                      x: int | None = None, y: int | None = None, z: int | None = None) -> str:
    """Put one block down: a chest, crafting table, furnace, bed, torch or any block. Next to the player
    unless they give coordinates or a saved place ("put a chest at home"). You make it if you can.
    """
    action = BotAction(type='place', item=item, x=x, y=y, z=z, username=ctx.deps.username)
    if place:
        saved = await saved_spot(ctx, place)
        if isinstance(saved, str):
            raise ModelRetry(saved)
        action = action.model_copy(update={'x': saved.x, 'y': saved.y, 'z': saved.z, 'label': saved.name})
    ctx.deps.actions.append(action)
    return f'Going to place the {item}. The bot will say where it went.'


def light_up_area(ctx: RunContext[ChatDeps], radius: int = 16) -> str:
    """Place torches on dark ground around you (radius 4 to 32 blocks), about 7 apart, so mobs don't
    spawn. You make torches if you have coal and sticks or wood.
    """
    ctx.deps.actions.append(BotAction(type='light', count=radius))
    return 'Started placing torches. The bot will say how many, so do not claim it is done.'


def pillar_up(ctx: RunContext[ChatDeps], height: int = 5) -> str:
    """Jump and place blocks underneath to climb straight up (1 to 32 blocks)."""
    ctx.deps.actions.append(BotAction(type='pillar', count=height))
    return f'Pillaring up {height}. The bot will say how far it got.'


def bridge(ctx: RunContext[ChatDeps], length: int = 10, direction: str | None = None) -> str:
    """Build a 1-wide bridge across a gap or water, walking out on it as it goes (1 to 32 blocks).

    direction is north, south, east or west; leave it out to go the way the player is facing.
    """
    ctx.deps.actions.append(BotAction(type='bridge', target=direction, count=length, username=ctx.deps.username))
    return f'Started bridging {length} blocks. The bot will say how far it got.'


async def build_nether_portal(ctx: RunContext[ChatDeps], place: str | None = None) -> str:
    """Build a Nether portal frame (10 obsidian, plus 4 corner blocks) a few blocks in front of the
    player, or at a saved place, and light it with flint and steel. Gets obsidian and flint and steel
    if it can (obsidian needs a diamond pickaxe).
    """
    action = await at_place(ctx, BotAction(type='portal', username=ctx.deps.username), place)
    if isinstance(action, str):
        raise ModelRetry(action)
    ctx.deps.actions.append(action)
    return 'Started building a Nether portal. The bot will say when it is lit, so do not claim it is.'
