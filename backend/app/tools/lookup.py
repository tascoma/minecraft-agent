"""Lookups of the bot's inventory and surroundings, from the state it sent."""
from pydantic_ai import RunContext

from app.agents.deps import ChatDeps
from app.services import world
from app.tools.common import NO_STATE


def check_inventory(ctx: RunContext[ChatDeps]) -> str:
    """List the items in your inventory."""
    return world.describe_inventory(ctx.deps.state) if ctx.deps.state else NO_STATE


def look_around(ctx: RunContext[ChatDeps]) -> str:
    """List notable blocks within 32 blocks: ores, trees, water, lava, sand, gravel, crafting tables, furnaces, chests and beds."""
    return world.describe_blocks(ctx.deps.state) if ctx.deps.state else NO_STATE


def nearby_entities(ctx: RunContext[ChatDeps]) -> str:
    """List mobs, animals, players and dropped items within 32 blocks, nearest first."""
    return world.describe_entities(ctx.deps.state) if ctx.deps.state else NO_STATE


def where_are_we(ctx: RunContext[ChatDeps]) -> str:
    """Give your coordinates, and where the player talking to you is and how far away."""
    return world.describe_location(ctx.deps.state, ctx.deps.username) if ctx.deps.state else NO_STATE
