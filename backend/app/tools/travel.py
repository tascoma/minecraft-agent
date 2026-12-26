"""Portals and the eye of ender."""
from pydantic_ai import RunContext

from app.agents.deps import ChatDeps
from app.schemas.chat import BotAction


def enter_portal(ctx: RunContext[ChatDeps]) -> str:
    """Walk into the nearest portal (within 32 blocks) to go to the Nether or back. You also follow the
    player through a portal by yourself when you're following them.
    """
    ctx.deps.actions.append(BotAction(type='enter_portal'))
    return 'Heading through the portal. The bot will say when it arrives.'


def throw_ender_eye(ctx: RunContext[ChatDeps]) -> str:
    """Throw an eye of ender (Overworld only) and say which way it flies, towards the stronghold. If it
    goes straight down, the stronghold is right below.
    """
    ctx.deps.actions.append(BotAction(type='throw_eye'))
    return 'Throwing an eye of ender. The bot will say which way it went.'
