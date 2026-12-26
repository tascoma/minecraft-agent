"""Villager trades."""
from pydantic_ai import RunContext

from app.agents.deps import ChatDeps
from app.schemas.chat import BotAction


def villager_trades(ctx: RunContext[ChatDeps]) -> str:
    """Look at what the nearest villager trades and say it in chat."""
    ctx.deps.actions.append(BotAction(type='trades'))
    return 'Checking the villager. The bot will list the trades in chat.'


def trade_with_villager(ctx: RunContext[ChatDeps], item: str, count: int = 1) -> str:
    """Buy an item from a villager nearby that sells it ("an iron pickaxe", "bread"), paying with what
    you have (usually emeralds). Only when the player asks.
    """
    ctx.deps.actions.append(BotAction(type='trade', item=item, count=count))
    return f'Looking for a villager who sells {item}. The bot will say how it went.'
