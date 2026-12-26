from collections.abc import Iterator

import logfire
import pytest
from fastapi.testclient import TestClient
from opentelemetry.sdk._logs.export import InMemoryLogRecordExporter, SimpleLogRecordProcessor
from opentelemetry.sdk.trace.export import SimpleSpanProcessor
from opentelemetry.sdk.trace.export.in_memory_span_exporter import InMemorySpanExporter
from pydantic import SecretStr
from pydantic_ai import Agent
from pydantic_ai.messages import ModelResponse, TextPart, ToolCallPart
from pydantic_ai.models.function import FunctionModel

from app.agents.agent import OUTPUT_TYPES, agent
from app.agents.deps import ChatDeps
from app.core.config import Settings, get_settings
from app.core.tracing import setup_tracing
from app.databases.session import SessionLocal
from app.main import app
from app.services import chat as chat_service

SECRET = '98765'


@pytest.fixture
def logs() -> InMemoryLogRecordExporter:
    return InMemoryLogRecordExporter()


@pytest.fixture
def traces(monkeypatch: pytest.MonkeyPatch, logs: InMemoryLogRecordExporter) -> Iterator[InMemorySpanExporter]:
    """Turn tracing on as the app does, but keep the traces in memory."""
    exporter = InMemorySpanExporter()
    configure = logfire.configure

    def configure_locally(**options) -> None:
        options |= {'token': None, 'send_to_logfire': False}
        configure(
            **options,
            additional_span_processors=[SimpleSpanProcessor(exporter)],
            advanced=logfire.AdvancedOptions(log_record_processors=[SimpleLogRecordProcessor(logs)]),
        )

    monkeypatch.setattr(logfire, 'configure', configure_locally)
    setup_tracing(Settings(logfire_token=SecretStr('test')))
    yield exporter
    Agent.instrument_all(False)
    configure(send_to_logfire=False, console=False)


def run(*steps: ModelResponse | Exception) -> None:
    """Tell the agent something private. Each model request gets the next response, or raises."""
    remaining = iter(steps)

    def respond(messages, info):
        step = next(remaining)
        if isinstance(step, Exception):
            raise step
        return step

    with agent.override(model=FunctionModel(respond)):
        agent.run_sync(f'Steve: my locker code is {SECRET}', deps=ChatDeps(username='Steve', sessions=SessionLocal), output_type=OUTPUT_TYPES)


def test_traces_show_the_steps_but_not_the_content(traces: InMemorySpanExporter):
    run(
        ModelResponse(parts=[ToolCallPart('remember_note', {'note': f'locker code {SECRET}'})]),
        ModelResponse(parts=[TextPart(f'Got it, {SECRET}.')]),
    )
    spans = traces.get_finished_spans()
    names = [s.name for s in spans]
    assert 'invoke_agent minecraft' in names
    assert 'execute_tool remember_note' in names
    assert SECRET not in ''.join(s.to_json() for s in spans)


@pytest.mark.parametrize(
    'step',
    [
        # An action tool's mistake goes back to the model with the place name in it.
        ModelResponse(parts=[ToolCallPart('go_to_place', {'name': f'vault {SECRET}'})]),
        RuntimeError(f'the provider repeated {SECRET}'),
    ],
)
def test_failed_runs_leave_out_the_content_too(traces: InMemorySpanExporter, step):
    with pytest.raises(Exception):
        run(step, step, step)
    spans = traces.get_finished_spans()
    assert any(event.name == 'exception' for s in spans for event in s.events)
    assert SECRET not in ''.join(s.to_json() for s in spans)


def test_health_checks_are_not_traced(traces: InMemorySpanExporter):
    client = TestClient(app)
    assert client.get('/health').status_code == 200
    assert not traces.get_finished_spans()
    client.get('/not-a-route')  # other requests still are
    assert traces.get_finished_spans()


def test_crashed_requests_leave_out_the_error_message(
    traces: InMemorySpanExporter, logs: InMemoryLogRecordExporter, monkeypatch: pytest.MonkeyPatch
):
    async def crash(*args):
        raise RuntimeError(f'the journal repeated {SECRET}')

    monkeypatch.setattr(chat_service, 'handle_chat', crash)
    client = TestClient(app, raise_server_exceptions=False)
    assert client.post('/chat', json={'username': 'Steve', 'message': 'hi'}).status_code == 500
    spans = traces.get_finished_spans()
    assert spans
    assert SECRET not in ''.join(s.to_json() for s in spans)
    assert SECRET not in ''.join(r.to_json() for r in logs.get_finished_logs())


def test_tracing_is_off_without_a_token(monkeypatch: pytest.MonkeyPatch):
    monkeypatch.setattr(logfire, 'configure', lambda **_: pytest.fail('tracing was turned on'))
    setup_tracing(Settings(logfire_token=None))
    setup_tracing(Settings(logfire_token=SecretStr('')))
    assert not get_settings().logfire_token  # tests never send traces, whatever is in .env
