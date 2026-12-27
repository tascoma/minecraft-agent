#!/usr/bin/env python3
"""Measure what each part of the agent's prompt costs, with Anthropic's free count_tokens endpoint.

    cd backend && uv run python scripts/count-prompt-tokens.py

Runs the agent once against a stub model to capture the tool definitions and instructions it would
send, then counts them separately: the tools alone, the instructions, and the status line a
typical state adds. Counts through the Pydantic AI Gateway (PYDANTIC_AI_GATEWAY_API_KEY in
backend/.env); if the gateway won't count tokens, set ANTHROPIC_API_KEY in the shell to ask Anthropic directly. Fills in the table in
docs/plans/archive/optimization-plan.md.
"""
import asyncio
import os
import sys
from pathlib import Path

BACKEND = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(BACKEND), str(BACKEND / 'tests')]

from anthropic import AsyncAnthropic  # noqa: E402
from pydantic_ai.messages import ModelResponse, TextPart  # noqa: E402
from pydantic_ai.models.function import AgentInfo, FunctionModel  # noqa: E402

from app.agents.agent import OUTPUT_TYPES, agent, agent_model  # noqa: E402
from app.agents.deps import ChatDeps  # noqa: E402
from app.databases.session import SessionLocal  # noqa: E402
from app.services import world  # noqa: E402
from test_world import make_state  # noqa: E402


async def capture(deps: ChatDeps) -> tuple[list[dict], str]:
    """The tool definitions (Anthropic format) and the instructions of one run."""
    seen: dict = {}

    def stub(messages, info: AgentInfo) -> ModelResponse:
        seen['tools'] = [
            {'name': t.name, 'description': t.description or '', 'input_schema': t.parameters_json_schema}
            # The action tools are output tools since Phase 2; they are sent as tools like the rest.
            for t in [*info.function_tools, *info.output_tools]
        ]
        seen['instructions'] = messages[0].instructions or ''
        return ModelResponse(parts=[TextPart(content='ok')])

    with agent.override(model=FunctionModel(stub)):
        await agent.run('Steve: hi', deps=deps, output_type=OUTPUT_TYPES)
    return seen['tools'], seen['instructions']


def anthropic_client() -> tuple[AsyncAnthropic, str, str]:
    """A client for count_tokens, the model name, and where the requests go."""
    gateway_model = agent_model()
    if key := os.environ.get('ANTHROPIC_API_KEY'):
        return AsyncAnthropic(api_key=key), gateway_model.model_name, 'Anthropic'
    # The gateway model's own client: the gateway's Anthropic route, with the gateway key.
    return gateway_model.client, gateway_model.model_name, 'Pydantic AI Gateway'


async def main() -> None:
    client, model, via = anthropic_client()

    async def count(*, tools=None, system: str | None = None) -> int:
        kwargs = {'tools': tools} if tools else {}
        if system:
            kwargs['system'] = system
        result = await client.messages.count_tokens(model=model, messages=[{'role': 'user', 'content': 'hi'}], **kwargs)
        return result.input_tokens

    tools, instructions = await capture(ChatDeps(username='Steve', sessions=SessionLocal, state=make_state()))
    status = world.describe_status(make_state())
    baseline = await count()
    rows = [
        (f'Tool definitions ({len(tools)} tools)', await count(tools=tools) - baseline),
        ('Instructions (cached; they change only with notes, places, chests, events)', await count(system=instructions) - baseline),
        ('A typical status line (leads each message, so it is not cached)', await count(system=status) - baseline),
    ]
    print(f'Model: {model} (counted by {via})\n')
    for name, tokens in rows:
        print(f'{tokens:>7,}  {name}')


if __name__ == '__main__':
    asyncio.run(main())
