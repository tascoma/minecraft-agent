"""Moving around: following, coming over, going to coordinates or saved places, exploring."""
from pydantic_ai import RunContext

from app.agents.deps import ChatDeps
from app.schemas.chat import BotAction


def follow_player(ctx: RunContext[ChatDeps]) -> str:
    """Start following the player who is talking to you, staying a few blocks behind them."""
    ctx.deps.actions.append(BotAction(type='follow', username=ctx.deps.username))
    return f'Now following {ctx.deps.username}.'


def stay_here(ctx: RunContext[ChatDeps]) -> str:
    """Stop whatever you're doing (following, walking somewhere) and stand still. Use for "stop", "wait" and "stay here"."""
    ctx.deps.actions.append(BotAction(type='stay'))
    return 'Stopped. Standing still.'


def come_here(ctx: RunContext[ChatDeps]) -> str:
    """Walk over to the player who is talking to you once, then wait next to them (not follow)."""
    ctx.deps.actions.append(BotAction(type='come', username=ctx.deps.username))
    return f'Walking over to {ctx.deps.username}.'


def teleport_to_player(ctx: RunContext[ChatDeps]) -> str:
    """Teleport instantly next to the player who is talking to you, using /tp.

    Only when they ask you to teleport. Needs commands allowed in the world; the bot says if it fails.
    """
    ctx.deps.actions.append(BotAction(type='teleport', username=ctx.deps.username))
    return 'Teleport requested. The bot will say in chat whether it worked, so do not say you have teleported.'


def recover_items(ctx: RunContext[ChatDeps]) -> str:
    """Go back to where you last died and pick up your dropped items. Items vanish 5 minutes after death.

    Only when the player asks you to get your things back.
    """
    ctx.deps.actions.append(BotAction(type='recover'))
    return 'Going back for the items. The bot will say in chat how it went.'


def explore(ctx: RunContext[ChatDeps], direction: str | None = None, distance: int = 100) -> str:
    """Go exploring: walk `distance` blocks (25 to 300) north, south, east or west (leave direction out
    for the way the player is facing), noting biomes, villages, animals, exposed ore and lava, then
    come back and report.
    """
    ctx.deps.actions.append(BotAction(type='explore', target=direction, count=distance, username=ctx.deps.username))
    return f'Setting off to explore. The bot will report what it found when it gets back, so do not make anything up.'


def go_to(ctx: RunContext[ChatDeps], x: int, z: int, y: int | None = None) -> str:
    """Walk to coordinates and wait there. Leave y out if the player only gave x and z."""
    ctx.deps.actions.append(BotAction(type='goto', x=x, y=y, z=z))
    return f'Walking to ({x}, {z}).' if y is None else f'Walking to ({x}, {y}, {z}).'
