"""Fighting, guarding and hunting."""
from pydantic_ai import RunContext
from pydantic_ai.exceptions import ModelRetry

from app.agents.deps import ChatDeps
from app.schemas.chat import BotAction
from app.services import world
from app.tools.common import NO_STATE, saved_spot


def attack(ctx: RunContext[ChatDeps], target: str | None = None) -> str:
    """Attack a mob, e.g. "zombie", "skeleton", "cow". Leave target out for the nearest hostile mob.

    Use it whenever the player asks you to kill or hunt something, including farm animals for food
    (cows, pigs, chickens, sheep). You already fight back and defend the player by yourself. The bot
    refuses players, villagers, golems and pets on its own, and backs away from creepers.
    """
    ctx.deps.actions.append(BotAction(type='attack', target=target))
    what = f'the {target}' if target else 'the nearest hostile mob'
    return f'Going after {what}. The bot will say in chat how it went, so do not claim it is dead.'


async def guard_area(ctx: RunContext[ChatDeps], place: str | None = None) -> str:
    """Stand guard at a saved place (e.g. "home", "base") or, with no place, where the player is standing.

    You fight hostile mobs that come within 12 blocks and go back to your post after each fight,
    until the player tells you to do something else.
    """
    if place:
        saved = await saved_spot(ctx, place)
        if isinstance(saved, str):
            raise ModelRetry(saved)
        ctx.deps.actions.append(BotAction(type='guard', x=saved.x, y=saved.y, z=saved.z, label=saved.name))
        return f'Heading to guard {saved.name}. The bot will say in chat when it is on guard.'
    state = ctx.deps.state
    if not state:
        raise ModelRetry(NO_STATE)
    pos = state.player_position or state.position
    ctx.deps.actions.append(BotAction(type='guard', x=pos.x, y=pos.y, z=pos.z))
    return f'Guarding {world.format_position(pos)}. The bot will say in chat when it is on guard.'


def hunt(ctx: RunContext[ChatDeps], animal: str, count: int = 1) -> str:
    """Hunt animals for food or leather and pick up what they drop: "cow", "pig", "chicken", "sheep",
    "rabbit". Also monsters for what they drop: "blaze" (blaze rods), "enderman" (ender pearls),
    "spider" (string), "skeleton" (bones). Count is 1 to 64. With animals you skip babies and leave the
    last two of a kind so they can breed.
    """
    ctx.deps.actions.append(BotAction(type='hunt', target=animal, count=count))
    return f'Started hunting {count} {animal}. The bot will report how it goes, so do not claim it is done.'
