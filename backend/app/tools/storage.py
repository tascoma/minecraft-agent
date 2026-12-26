"""Chests: storing, taking, inspecting, sorting and looking things up."""
from pydantic_ai import RunContext
from pydantic_ai.exceptions import ModelRetry

from app.agents.deps import ChatDeps
from app.schemas.chat import BotAction
from app.services.chests import distance
from app.tools.common import at_place


def store_items(ctx: RunContext[ChatDeps], item: str = 'everything', count: int | None = None, place: str | None = None) -> str:
    """Put items into chests: one item ("cobblestone"), or "everything" (keeps tools, weapons, armor,
    food and torches). Uses chests near you, or near a saved place ("put it all away at home").
    Leave count out for all of it.
    """
    action = at_place(ctx, BotAction(type='store', item=item, count=count), place)
    if isinstance(action, str):
        raise ModelRetry(action)
    ctx.deps.actions.append(action)
    return 'Going to put things away. The bot will say what it stored, so do not claim it is done.'


def take_items(ctx: RunContext[ChatDeps], item: str, count: int | None = None, place: str | None = None) -> str:
    """Take items out of chests ("grab 10 iron"): tries chests you remember having it first, then
    opens the chests nearby. Leave count out for all of it. Only when the player asks.
    """
    action = at_place(ctx, BotAction(type='take', item=item, count=count), place)
    if isinstance(action, str):
        raise ModelRetry(action)
    ctx.deps.actions.append(action)
    return f'Going to get the {item}. The bot will say what it found, so do not claim it has it.'


def check_chests(ctx: RunContext[ChatDeps], place: str | None = None) -> str:
    """Open every chest nearby (or near a saved place) to see and remember what's in them."""
    action = at_place(ctx, BotAction(type='inspect'), place)
    if isinstance(action, str):
        raise ModelRetry(action)
    ctx.deps.actions.append(action)
    return 'Going to look in the chests. The bot will report what is in them.'


def sort_chests(ctx: RunContext[ChatDeps], place: str | None = None) -> str:
    """Tidy the chests nearby (or near a saved place) so each kind of item is in one chest."""
    action = at_place(ctx, BotAction(type='sort'), place)
    if isinstance(action, str):
        raise ModelRetry(action)
    ctx.deps.actions.append(action)
    return 'Going to sort the chests. The bot will say when it is done.'


def find_item(ctx: RunContext[ChatDeps], item: str) -> str:
    """Where an item is stored, from what you saw last time you opened the chests. Use it before
    answering "where's my iron?" or before deciding whether to take something out.
    """
    found = ctx.deps.chests.find(item)
    if not found:
        known = len(ctx.deps.chests.all())
        return f'No {item} in the {known} chests you remember.' if known else 'You have not looked in any chests yet.'
    here = ctx.deps.state.position if ctx.deps.state else None
    lines = []
    for chest, items in found[:5]:
        what = ', '.join(f'{n} {name}' for name, n in items.items())
        away = f', {distance(chest, here):.0f} blocks away' if here and ctx.deps.state.dimension == chest.dimension else ''
        lines.append(f'{what} in the chest at ({chest.x}, {chest.y}, {chest.z}){away}')
    return '; '.join(lines) + '.'
