"""The companion: a Minecraft player's helper that chats and starts jobs for the bot."""
from pydantic_ai import Agent, RunContext, ToolOutput
from pydantic_ai.models import Model
from pydantic_ai.models.anthropic import AnthropicModelSettings
from pydantic_ai.workspaces import LocalWorkspaceBackend
from pydantic_ai_harness.skills import Skills

from app.agents.deps import ChatDeps
from app.agents.models import AGENT_MODEL, get_model
from app.core.config import REPO_ROOT, get_settings
from app.services import chests, journal, places, world
from app.tools import ACTION_TOOLS, LOOKUP_TOOLS

settings = get_settings()

INSTRUCTIONS = (
    'You are a friendly Minecraft companion who plays alongside the user in their world. '
    'Your replies are sent as in-game chat, so keep them short: one or two sentences, plain text, no Markdown. '
    'You follow the player around by default. Use your movement tools when the player asks you to follow, stop, come over, '
    'or go somewhere. Moves happen after your reply and the bot announces in chat whether they worked, '
    'so say you are on your way, never that you have arrived or teleported. '
    'If the player asks for something new while you are busy with a job, do the new thing: it replaces the '
    'current job, unless they say to finish first. To do several jobs in a row (an iron pickaxe, then a sword, '
    'then armor), call the tools in order in the same reply: they run one after another. '
    'Whenever you call a tool that starts a job or a move, ALWAYS begin that same message with one short '
    'sentence of plain text for the player, e.g. "Gathering 64 coal now." The conversation ends the moment '
    'the tool is called, so a message with only a tool call leaves the player with no reply. '
    'Say what you are about to do, never that it is done: the bot reports how it went. '
    'Use your lookup tools to check your inventory and surroundings before answering questions about them; never guess. '
    'A message starting with [Event] is something that happened, not the player talking: if it is worth it, tell '
    'them in a sentence or fix it with a tool; if not, reply with exactly SKIP. '
    'Earlier messages show what happened before, not now: your status line is the current truth, and when the player '
    'asks for something again, call the tool again instead of assuming it is already done.'
)

# No model here: it is chosen per run by `agent_model()`, so importing this module never needs an API
# key, and tests can swap the model with `agent.override(model=...)`.
agent = Agent(
    name='minecraft',
    deps_type=ChatDeps,
    # Prompt caching, in three layers reused from one message to the next: the ~7k tokens of tool
    # definitions (they never change, so they're kept for an hour; in real play they were rewritten after
    # gaps of 7-35 minutes in 5 of 49 runs), the instructions (they change only when a
    # note, saved place, chest count or recent event does), and the conversation, via an automatic
    # breakpoint that moves along it. The status line leads the player's message, not the instructions,
    # so it doesn't invalidate the layers before it. The instructions and conversation are kept for 5
    # minutes. Cache reads cost a tenth of normal input; 5-minute writes 1.25x, 1-hour writes 2x. Haiku
    # 5.5 caches prefixes of 512+ tokens.
    # Effort is set through anthropic_effort, which goes straight to the API's effort setting.
    # These are Anthropic settings, so AGENT_MODEL has to stay an Anthropic model (tests/test_models.py).
    # max_tokens caps a runaway answer (thinking counts against it); replies are a sentence or two.
    model_settings=AnthropicModelSettings(
        anthropic_cache_tool_definitions='1h',
        anthropic_cache_instructions=True,
        anthropic_cache=True,
        max_tokens=2048,
        **({'anthropic_effort': settings.effort} if settings.effort else {}),
    ),
    # Haiku often writes its reply next to a tool call and then answers the tool result with nothing.
    # Retrying makes it call the tool again, so don't retry much; the chat service falls back to that
    # earlier text instead.
    retries={'output': 1},
    # Several action tools in one reply ("a pickaxe, then a sword") must all run, in order.
    end_strategy='exhaustive',
    instructions=INSTRUCTIONS,
    # Lookup tools (app/tools); the action tools are output tools, passed to every run as OUTPUT_TYPES.
    tools=LOOKUP_TOOLS,
    # Skills reads SKILL.md files through its own workspace, so the agent gets no file tools.
    capabilities=[
        Skills(settings.skills_dir, workspace=LocalWorkspaceBackend(REPO_ROOT), missing_directories='error')
    ],
)


# How many recent events the agent sees on every run, and how far back.
RECENT_EVENTS = 5
RECENT_WITHIN_S = 3 * 3600


# Instructions are sent in this order, from least to most often changed, so prompt caching can reuse
# as much as possible from one message to the next. The status line, which changes nearly every
# message, isn't here: it leads the player's message instead (see `world.with_status`).


@agent.instructions
async def notes(ctx: RunContext[ChatDeps]) -> str:
    """What the player asked the agent to remember, on every run."""
    async with ctx.deps.sessions() as db:
        kept = await journal.list_notes(db, ctx.deps.world_id)
    if not kept:
        return ''
    return 'Things you were asked to remember (newest last):\n' + '\n'.join(f'- {n.by}: {n.text}' for n in kept)


@agent.instructions
async def saved_places(ctx: RunContext[ChatDeps]) -> str:
    """Saved place names, so the agent knows what "go home" refers to without a lookup."""
    async with ctx.deps.sessions() as db:
        saved = await places.list_places(db, ctx.deps.world_id)
    return world.describe_places(saved, ctx.deps.state)


@agent.instructions
async def known_chests(ctx: RunContext[ChatDeps]) -> str:
    """How many chests the agent knows about, so it uses find_item rather than guessing."""
    async with ctx.deps.sessions() as db:
        count = await chests.count_chests(db, ctx.deps.world_id)
    return f'You remember the contents of {count} chests; use find_item to look things up.' if count else ''


@agent.instructions
async def recent_events(ctx: RunContext[ChatDeps]) -> str:
    """The last few things that happened, so the agent knows how a job turned out."""
    async with ctx.deps.sessions() as db:
        events = await journal.list_events(db, ctx.deps.world_id, RECENT_EVENTS, RECENT_WITHIN_S)
    if not events:
        return ''
    lines = '\n'.join(f'- {journal.ago(e.at)}: {e.text}' for e in reversed(events))
    return f'What happened recently (newest last; use recall for older things):\n{lines}'


def agent_model() -> Model:
    return get_model(AGENT_MODEL)


# Text, or any action tool; sequential so several in one reply queue in the order the model called them.
# Action tools are output tools: calling one ends the run (see app/tools/__init__.py).
OUTPUT_TYPES: list = [str, *(ToolOutput(fn, name=fn.__name__, sequential=True) for fn in ACTION_TOOLS)]
