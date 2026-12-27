"""Handling the bot's chat and events: the answers that need no agent, the hourly budget, and agent runs
(with their logging, fallbacks and the reply the player sees)."""
import logging
import re
import time

from pydantic_ai import capture_run_messages
from pydantic_ai.exceptions import UnexpectedModelBehavior
from pydantic_ai.messages import (
    ModelMessage,
    ModelRequest,
    ModelResponse,
    TextPart,
    ToolCallPart,
    ToolReturnPart,
    UserPromptPart,
)
from pydantic_ai.usage import RunUsage

from app.agents.agent import OUTPUT_TYPES, agent, agent_model
from app.agents.models import AGENT_MODEL
from app.agents.deps import ChatDeps
from app.tools import NO_STATE
from app.schemas.chat import BotAction, BotState, ChatRequest, ChatResponse, EventReport, ProtectedSpot
from app.schemas.world import Event
from app.databases.session import SessionFactory
from app.models import RunRow
from app.services import journal, places, world
from app.services.memory import memory
from app.core.config import get_settings
from app.services.budget import Budget, basic_command
from app.services.commands import COMMANDS, asks_about_spend, exact_command, exchange, is_small_talk
from app.services.runlog import log_run

logger = logging.getLogger(__name__)

# Said in chat when the agent's tools ran but it never wrote any reply text at all.
FALLBACK_REPLY = 'On it!'

settings = get_settings()
budget = Budget(settings.budget_dollars_per_hour, AGENT_MODEL)
# When the agent last reacted to an event, to keep reactions rare.
last_reaction = float('-inf')


def usage_of(messages: list[ModelMessage]) -> RunUsage:
    """The token usage of a run's model responses, for a run that failed before giving a result."""
    usage = RunUsage()
    for message in messages:
        if isinstance(message, ModelResponse):
            usage.incr(message.usage)
    return usage


def log_agent_run(
    runs: list[RunRow],
    kind: str,
    username: str,
    started: float,
    usage: RunUsage,
    cost: float,
    messages: list[ModelMessage],
    **said: str | None,
) -> None:
    """`said`: the world_id, message, reply and error to keep with the run."""
    log_run(
        runs,
        kind,
        username=username,
        model=AGENT_MODEL,
        effort=settings.effort,
        seconds=time.perf_counter() - started,
        usage=usage,
        cost=cost,
        messages=messages,
        **said,
    )


def over_budget(request: ChatRequest) -> ChatResponse:
    """The reply when the hour's Claude budget is spent: handle the basic commands without the agent."""
    wait = f'about {budget.minutes_until_free()} min'
    command = basic_command(request.message)
    if command == 'stay':
        return ChatResponse(reply='Stopping.', actions=[BotAction(type='stay')])
    if command in ('follow', 'come'):
        return ChatResponse(reply='Coming!', actions=[BotAction(type=command, username=request.username)])
    return ChatResponse(
        reply=f"I've used my thinking budget for this hour, so I can only follow, stay or come for {wait}. "
        'I still fight, eat and keep myself safe.'
    )


def spoken(reply: str) -> str:
    """The agent replies SKIP when there is nothing worth saying (an event that needs no comment, a
    "lol"). That means say nothing, in chat as well as for events."""
    return '' if reply.strip().upper() == 'SKIP' else reply


def last_text(messages: list[ModelMessage]) -> str | None:
    """The last thing the model wrote, even if it came alongside a tool call rather than as the final answer."""
    for message in reversed(messages):
        if isinstance(message, ModelResponse):
            for part in reversed(message.parts):
                if isinstance(part, TextPart) and part.content.strip():
                    return part.content.strip()
    return None


def from_tool_result(result: str) -> str:
    """The part of an action tool's result that is fit to say: "Started gathering 64 coal." from
    "Started gathering 64 coal. The bot will report how it goes, so do not claim it is done."."""
    sentences = re.split(r'(?<=[.!?])\s+', result.strip())
    return ' '.join(s for s in sentences if not s.startswith('The bot') and 'do not' not in s)


def final_reply(messages: list[ModelMessage], output: str) -> str:
    """What the bot says after a successful run. A run that ended on an action tool has the tool's
    result as its output, which is for the model, not the player: the reply is the text the model
    wrote in the same message as the call, or if it wrote none, what the tool says it started."""
    last = next((m for m in reversed(messages) if isinstance(m, ModelResponse)), None)
    if last is None or not any(isinstance(p, ToolCallPart) for p in last.parts):
        return output
    written = ' '.join(p.content.strip() for p in last.parts if isinstance(p, TextPart) and p.content.strip())
    return written or from_tool_result(output) or FALLBACK_REPLY


def unique_actions(actions: list[BotAction]) -> list[BotAction]:
    """Drop back-to-back repeats: when the model retries it often calls the same tool again.
    Non-adjacent repeats stay, so "follow, stay, follow" still ends with following."""
    return [a for i, a in enumerate(actions) if i == 0 or a != actions[i - 1]]


def log_messages(messages: list[ModelMessage], *, failed: bool = False) -> None:
    for message in messages:
        for part in message.parts:
            if isinstance(message, ModelResponse) and isinstance(part, ToolCallPart):
                logger.info('tool call %s(%s)', part.tool_name, part.args_as_json_str())
            elif isinstance(message, ModelRequest) and isinstance(part, ToolReturnPart):
                logger.info('tool result %s: %s', part.tool_name, part.model_response_str())
            elif failed and isinstance(part, TextPart):
                logger.info('model text: %r', part.content)
        # A failed run is often the model answering with nothing at all; make that visible.
        if failed and isinstance(message, ModelResponse) and not any(p.has_content() for p in message.parts):
            logger.info('model returned an empty response')


async def handle_event(
    report: EventReport, world_id: str, sessions: SessionFactory, runs: list[RunRow]
) -> ChatResponse:
    """The bot reports something that happened (a job finished, it died, it changed dimension). It
    goes in the journal for the agent to read later, at no cost. When the bot marks it worth reacting
    to (a job failed, it died) and reactions are on, the agent also gets a turn to say or do
    something, at most once every few minutes and within the budget."""
    async with sessions() as db:
        await journal.save_event(db, world_id, Event(kind=report.kind, text=report.text))
    if not (report.react and report.player and settings.react_to_events):
        return ChatResponse(reply='')
    global last_reaction
    if time.monotonic() - last_reaction < settings.react_min_gap_s or budget.exhausted():
        logger.info('not reacting to event (too soon or over budget): %s', report.text)
        return ChatResponse(reply='')
    last_reaction = time.monotonic()
    logger.info('reacting to event for %s: %s', report.player, report.text)
    prompt = f'[Event, not something {report.player} said] {report.text}'
    return await run_agent(report.player, prompt, report.state, sessions, runs, kind='event')


def spent_phrase(amount: float) -> str:
    """"nothing", "less than $0.0001", "about $0.0042" (small amounts keep their digits) or "about $0.10"."""
    if amount <= 0:
        return 'nothing'
    if amount < 0.0001:
        return 'less than $0.0001'
    return f'about ${amount:.4f}' if amount < 0.01 else f'about ${amount:.2f}'


def spend_reply() -> str:
    """What the bot has cost in the last hour, from the budget."""
    spent = spent_phrase(budget.spent())
    if budget.dollars_per_hour <= 0:
        return f"I've spent {spent} on thinking in the last hour, and there is no limit set."
    reply = f"I've spent {spent} of my ${budget.dollars_per_hour:.2f} hourly budget in the last hour."
    if budget.exhausted():
        reply += f' That is all of it, so I only follow, stay and come for about {budget.minutes_until_free()} min.'
    return reply


def answer_without_agent(request: ChatRequest, runs: list[RunRow]) -> ChatResponse | None:
    """An exact command ("stay", "follow me") or small talk ("lol") is handled here, with no agent run,
    whatever the budget. Anything else, including a longer message that merely contains a command, is
    None and goes to the agent."""
    started = time.perf_counter()
    world_id = request.state.world_id if request.state else None
    name = settings.mc_username
    who = {'username': request.username, 'model': AGENT_MODEL, 'world_id': world_id, 'message': request.message}
    if asks_about_spend(request.message, name):
        reply = spend_reply()
        prompt = f'{request.username}: {request.message}'
        memory.remember(
            request.username,
            [ModelRequest(parts=[UserPromptPart(content=prompt)]), ModelResponse(parts=[TextPart(content=reply)])],
            world_id,
        )
        log_run(runs, 'fast', seconds=time.perf_counter() - started, reply=reply, **who)
        return ChatResponse(reply=reply)
    command = exact_command(request.message, name)
    if command:
        spec = COMMANDS[command]
        messages = exchange(command, f'{request.username}: {request.message}', request.username)
        memory.remember(request.username, messages, world_id)
        action = BotAction(type=command) if command == 'stay' else BotAction(type=command, username=request.username)
        log_run(runs, 'fast', seconds=time.perf_counter() - started, messages=messages, reply=spec.reply, **who)
        return ChatResponse(reply=spec.reply, actions=[action])
    # "ok" after the bot asked something is an answer, not small talk.
    if is_small_talk(request.message, name) and not memory.asked_question(request.username, world_id):
        log_run(runs, 'small_talk', seconds=time.perf_counter() - started, **who)
        return ChatResponse(reply='')
    return None


async def handle_chat(request: ChatRequest, sessions: SessionFactory, runs: list[RunRow]) -> ChatResponse:
    """A player's chat message: answered without the agent when it can be, otherwise one agent run
    within the hour's budget."""
    logger.info('chat from %s: %s', request.username, request.message)
    if (answer := answer_without_agent(request, runs)) is not None:
        return answer
    if budget.exhausted():
        logger.warning('over the budget of $%.2f/hour (spent $%.3f); not calling the agent', budget.dollars_per_hour, budget.spent())
        response = over_budget(request)
        log_run(
            runs,
            'over_budget',
            username=request.username,
            model=AGENT_MODEL,
            effort=settings.effort,
            world_id=request.state.world_id if request.state else None,
            message=request.message,
            reply=response.reply,
        )
        return response
    prompt = f'{request.username}: {request.message}'
    return await run_agent(request.username, prompt, request.state, sessions, runs)


async def protected_places(deps: ChatDeps) -> list[ProtectedSpot]:
    """The zones to send with a reply, read after the run because it may have saved or forgotten a place."""
    async with deps.sessions() as db:
        return await places.protected_spots(db, deps.world_id)


async def run_agent(
    username: str,
    prompt: str,
    state: BotState | None,
    sessions: SessionFactory,
    runs: list[RunRow],
    kind: str = 'chat',
) -> ChatResponse:
    """One agent run for `username`, with their recent conversation, logged and counted against the budget."""
    said = {'world_id': state.world_id if state else None, 'message': prompt.removeprefix(f'{username}: ')}
    status = world.describe_status(state) if state else NO_STATE
    if state:
        logger.info(status)
    # The status leads the message, not the instructions, so the instructions stay cacheable.
    prompt = world.with_status(prompt, status)
    started = time.perf_counter()
    world_id = said['world_id']
    deps = ChatDeps(username=username, sessions=sessions, state=state)
    with capture_run_messages() as messages:
        try:
            result = await agent.run(
                prompt,
                deps=deps,
                model=agent_model(),
                message_history=memory.history(username, world_id),
                output_type=OUTPUT_TYPES,
            )
        except UnexpectedModelBehavior as exc:
            log_messages(messages, failed=True)
            usage = usage_of(messages)
            cost = budget.record(usage)
            # The tools already did their job (e.g. queued "follow"); don't throw that away
            # just because the model ended with an empty message. Use what it said earlier.
            if deps.actions:
                reply = last_text(messages) or FALLBACK_REPLY
                logger.warning('agent ended without a reply; sending its actions with: %s', reply)
                log_agent_run(runs, 'fallback', username, started, usage, cost, messages, reply=reply, error=repr(exc), **said)
                memory.remember_fallback(username, messages, reply, world_id)
                return ChatResponse(
                    reply=spoken(reply), actions=unique_actions(deps.actions), protected_places=await protected_places(deps)
                )
            logger.exception('agent run failed for message from %s', username)
            log_agent_run(runs, 'error', username, started, usage, cost, messages, error=repr(exc), **said)
            raise
        except Exception as exc:
            log_messages(messages, failed=True)
            usage = usage_of(messages)
            cost = budget.record(usage)
            log_agent_run(runs, 'error', username, started, usage, cost, messages, error=repr(exc), **said)
            logger.exception('agent run failed for message from %s', username)
            raise

    log_messages(result.new_messages())
    memory.remember(username, result.new_messages(), world_id)
    reply = final_reply(result.new_messages(), result.output)
    usage = result.usage
    cost = budget.record(usage)
    log_agent_run(runs, kind, username, started, usage, cost, result.new_messages(), reply=spoken(reply), **said)
    logger.info(
        'reply to %s (%.1fs, %d in (%d cached, %d cache writes) / %d out tokens, %d requests, $%.4f, $%.3f this hour): %s',
        username,
        time.perf_counter() - started,
        usage.input_tokens,
        usage.cache_read_tokens,
        usage.cache_write_tokens,
        usage.output_tokens,
        usage.requests,
        cost,
        budget.spent(),
        reply,
    )
    return ChatResponse(
        reply=spoken(reply), actions=unique_actions(deps.actions), protected_places=await protected_places(deps)
    )
