"""Gathering, crafting and mining."""
from pydantic_ai import RunContext

from app.agents.deps import ChatDeps
from app.schemas.chat import BotAction


def collect(ctx: RunContext[ChatDeps], item: str, count: int) -> str:
    """Gather an item by breaking the blocks that drop it, e.g. "log" (any tree), "oak_log", "cobblestone",
    "dirt", "sand", "gravel", "coal", "raw_iron". Count is 1 to 64.

    Stone and coal need a pickaxe and iron a stone pickaxe or better; if you don't have one you make it
    first. You dig only while gathering, never near saved places, and never through blocks a player
    placed. It takes a while and replaces whatever you were doing; the bot reports progress in chat.
    """
    ctx.deps.actions.append(BotAction(type='collect', item=item, count=count))
    return f'Started gathering {count} {item}. The bot will report how it goes, so do not claim it is done.'


def make_item(ctx: RunContext[ChatDeps], item: str, count: int = 1) -> str:
    """Craft or smelt an item, e.g. "stone_pickaxe", "torch", "chest", "furnace", "iron_ingot", "glass",
    "cooked_beef". Use the item's Minecraft name. Count is 1 to 64. For several different items, call this
    once per item in the same reply (not one now and one later): they queue and run in order.

    You work out the whole chain yourself: planks from logs, sticks, a crafting table or furnace (placed
    and picked back up), and you gather missing materials, making any tool you need to mine them. For
    cooked meat you hunt the animal first if you have no raw meat. It
    takes a while and replaces whatever you were doing; the bot reports progress and the result in chat.
    """
    ctx.deps.actions.append(BotAction(type='make', item=item, count=count))
    return f'Started making {count} {item}. The bot will report how it goes, so do not claim it is done.'


def give_items(ctx: RunContext[ChatDeps], item: str, count: int | None = None) -> str:
    """Walk to the player who is talking to you and toss them an item from your inventory.

    Leave count out to give all of it. Check your inventory first if you're not sure you have it.
    """
    ctx.deps.actions.append(BotAction(type='give', username=ctx.deps.username, item=item, count=count))
    return f'Bringing {ctx.deps.username} the {item}. The bot will say what it handed over.'


def pick_up_items(ctx: RunContext[ChatDeps], radius: int = 8) -> str:
    """Pick up the dropped items lying within `radius` blocks (2 to 16). Only when the player asks: it
    would also take things they meant to leave. You pick up what mobs you kill drop by yourself.
    """
    ctx.deps.actions.append(BotAction(type='pickup', count=radius))
    return 'Picking things up. The bot will say how many.'


def mine_for(ctx: RunContext[ChatDeps], ore: str, count: int = 1) -> str:
    """Go on a mining trip for an ore: "diamond", "iron", "gold", "copper", "coal", "redstone", "lapis",
    "emerald". You look nearby, then dig down to the height it's most common at (diamonds around y -58)
    and tunnel outwards until you have `count` (1 to 64). Makes the pickaxe it needs first (diamonds
    need iron). Long and risky (caves, lava, mobs); you end up deep underground.
    """
    ctx.deps.actions.append(BotAction(type='mine', item=ore, count=count))
    return f'Started a mining trip for {count} {ore}. The bot will report, so do not claim it found any.'
