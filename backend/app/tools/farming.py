"""Crops, animals and fishing."""
from pydantic_ai import RunContext

from app.agents.deps import ChatDeps
from app.schemas.chat import BotAction


def harvest_crops(ctx: RunContext[ChatDeps], crop: str | None = None) -> str:
    """Harvest every ripe crop within 32 blocks (wheat, carrots, potatoes, beetroots) and replant them.
    Leave crop out to harvest all kinds.
    """
    ctx.deps.actions.append(BotAction(type='harvest', target=crop))
    return 'Started harvesting. The bot will report how many it got, so do not claim it is done.'


def plant_crops(ctx: RunContext[ChatDeps], crop: str = 'wheat', count: int = 16) -> str:
    """Plant a crop ("wheat", "carrots", "potatoes", "beetroots"): on empty farmland first, then by
    tilling dirt next to water (you make a hoe if you need one). For wheat you break grass for seeds
    if you have none; carrots and potatoes must be in your inventory. Count is 1 to 64.
    """
    ctx.deps.actions.append(BotAction(type='plant', target=crop, count=count))
    return f'Started planting {count} {crop}. The bot will report how it goes, so do not claim it is done.'


def breed_animals(ctx: RunContext[ChatDeps], animal: str) -> str:
    """Feed two grown animals of a kind so they have a baby: cows, sheep and goats eat wheat, pigs
    carrots, potatoes or beetroot, chickens seeds, rabbits carrots. Needs 2 of the food.
    """
    ctx.deps.actions.append(BotAction(type='breed', target=animal))
    return f'Going to breed {animal}. The bot will say how it went.'


def go_fishing(ctx: RunContext[ChatDeps], count: int = 5) -> str:
    """Fish in open water nearby until you catch `count` things (1 to 64). Needs a fishing rod; you make
    one if you have string.
    """
    ctx.deps.actions.append(BotAction(type='fish', count=count))
    return f'Going fishing for {count}. The bot will report what it catches, so do not claim it caught anything.'


def shear_sheep(ctx: RunContext[ChatDeps], count: int = 64) -> str:
    """Shear the woolly sheep nearby for wool (up to `count`). You make shears from iron if you need them."""
    ctx.deps.actions.append(BotAction(type='shear', count=count))
    return 'Started shearing. The bot will report how many, so do not claim it is done.'
