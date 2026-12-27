import logging
from datetime import UTC, datetime, timedelta

import pytest
from fastapi.testclient import TestClient
from pydantic_ai.messages import ModelResponse, TextPart
from pydantic_ai.models.function import FunctionModel
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine
from sqlalchemy.orm import Session

from app.agents.agent import agent
from app.core.logging import not_polling
from app.dependencies.db import get_sessions
from app.dependencies.monitoring import get_live_status
from app.main import app
from app.models import RunRow
from app.services import monitoring, runlog
from app.services.monitoring import LiveStatus
from tests.conftest import engine

PLAYER = {
    'health': 18, 'food': 15, 'position': {'x': 1, 'y': 64, 'z': 2}, 'dimension': 'overworld', 'time_of_day': 6000,
    'inventory': [{'name': 'iron_pickaxe', 'count': 1, 'durability': 0.5}],
    'task': {'description': 'getting 20 cobblestone', 'progress': '12/20', 'started_at': 1.0},
    'queue': ['making 8 torch'],
}
REPORT = {'username': 'Claude', 'server': 'localhost:25565', 'world_id': 'seed-a', 'player': PLAYER}


class Clock:
    now = 1_000_000.0

    def __call__(self):
        return self.now


@pytest.fixture
def clock():
    return Clock()


@pytest.fixture
def client(clock):
    live = LiveStatus(clock=clock)
    app.dependency_overrides[get_live_status] = lambda: live
    yield TestClient(app)
    app.dependency_overrides.clear()


def add_run(hours_ago=0.0, **overrides):
    values = dict(
        kind='chat', username='Steve', model='m', seconds=2, input_tokens=1000, cached_tokens=800,
        cache_write_tokens=0, output_tokens=50, requests=1, cost=0.001, tools=['collect'],
    )
    with Session(engine) as db:
        db.add(RunRow(at=datetime.now(UTC) - timedelta(hours=hours_ago), **(values | overrides)))
        db.commit()


def test_status_is_the_last_report_until_it_gets_old(client, clock):
    assert client.get('/api/status').json()['state'] == 'offline'
    assert client.post('/status', json=REPORT).status_code == 200
    status = client.get('/api/status').json()
    assert status['state'] == 'online'
    assert status['report']['player']['queue'] == ['making 8 torch']
    assert status['report']['player']['task']['progress'] == '12/20'
    client.post('/status', json={**REPORT, 'player': None})
    assert client.get('/api/status').json()['state'] == 'connecting'
    clock.now += 60
    assert client.get('/api/status').json()['state'] == 'offline'


def test_a_chat_is_kept_with_what_was_said(client):
    with agent.override(model=FunctionModel(lambda messages, info: ModelResponse(parts=[TextPart('Hello!')]))):
        client.post('/chat', json={'username': 'Steve', 'message': 'hi there friend'})
    client.post('/chat', json={'username': 'Steve', 'message': 'stop'})
    stop, hello = client.get('/api/runs').json()
    assert (hello['kind'], hello['message'], hello['reply']) == ('chat', 'hi there friend', 'Hello!')
    assert (stop['kind'], stop['message'], stop['reply'], stop['cost']) == ('fast', 'stop', 'Stopping.', 0)


def test_a_failed_chat_is_kept_with_its_error(client):
    def fail(messages, info):
        raise RuntimeError('boom')

    with agent.override(model=FunctionModel(fail)):
        TestClient(app, raise_server_exceptions=False).post('/chat', json={'username': 'Steve', 'message': 'hi there friend'})
    [run] = client.get('/api/runs').json()
    assert run['kind'] == 'error' and 'boom' in run['error'] and run['reply'] is None


def test_stop_works_without_the_database(client, caplog):
    nowhere = async_sessionmaker(create_async_engine('postgresql+psycopg://localhost:1/none'))
    app.dependency_overrides[get_sessions] = lambda: nowhere
    reply = client.post('/chat', json={'username': 'Steve', 'message': 'stop'}).json()
    assert reply['actions'][0]['type'] == 'stay'
    assert 'could not save the run' in caplog.text


@pytest.mark.anyio
async def test_the_reply_is_sent_before_the_run_is_saved(monkeypatch):
    """A slow database must not hold up "stop"."""
    order = []

    async def save_runs(db, runs):
        order.append('saved')

    monkeypatch.setattr(runlog, 'save_runs', save_runs)
    body = b'{"username": "Steve", "message": "stop"}'
    scope = {
        'type': 'http', 'asgi': {'version': '3.0'}, 'http_version': '1.1', 'method': 'POST', 'scheme': 'http',
        'path': '/chat', 'raw_path': b'/chat', 'query_string': b'', 'root_path': '', 'client': ('test', 1),
        'server': ('test', 80), 'headers': [(b'content-type', b'application/json')],
    }

    async def receive():
        return {'type': 'http.request', 'body': body, 'more_body': False}

    async def send(message):
        if message['type'] == 'http.response.body' and not message.get('more_body'):
            order.append('replied')

    await app(scope, receive, send)
    assert order == ['replied', 'saved']


def test_stats_add_up_and_include_empty_buckets(client):
    add_run()
    add_run(hours_ago=3, seconds=4, tools=['collect', 'make_item'])
    add_run(hours_ago=3, kind='fast', cost=0, input_tokens=0, cached_tokens=0, tools=[])
    add_run(hours_ago=3, kind='error', tools=[])
    add_run(hours_ago=24 * 3)
    day = client.get('/api/stats').json()
    assert (day['total']['agent_runs'], day['total']['free_runs'], day['total']['errors']) == (3, 1, 1)
    assert day['total']['cost'] == pytest.approx(0.003)
    assert day['cache_hit_rate'] == pytest.approx(0.8)
    assert day['tools'] == [{'name': 'collect', 'count': 2}, {'name': 'make_item', 'count': 1}]
    assert len(day['buckets']) == 25 and sum(b['agent_runs'] for b in day['buckets']) == 3
    week = client.get('/api/stats?range=7d').json()
    assert week['bucket'] == 'day' and len(week['buckets']) == 8 and week['total']['agent_runs'] == 4
    assert client.get('/api/stats?range=1y').status_code == 422


def test_performance_reports_come_back(client):
    report = {
        'window_ms': 300_000, 'lag_p50_ms': 1, 'lag_p99_ms': 5, 'lag_max_ms': 40, 'memory_mb': 250,
        'handlers': [{'name': 'combat.tick', 'calls': 10, 'avg_ms': 0.1, 'max_ms': 1, 'core_percent': 0.2}],
    }
    assert client.post('/perf', json=report).status_code == 200
    [sample] = client.get('/api/perf').json()
    assert sample.pop('at') > 0 and sample == report


def test_world_memory_is_listed_per_world(client):
    client.post('/events?world=seed-a', json={'kind': 'job', 'text': 'first'})
    client.post('/events?world=seed-a', json={'kind': 'job', 'text': 'second'})
    client.post('/chests?world=seed-b', json={'x': 1, 'y': 2, 'z': 3, 'dimension': 'overworld', 'items': {'bread': 3}})
    assert client.get('/api/worlds').json() == ['seed-a', 'seed-b']
    assert [e['text'] for e in client.get('/api/events?world=seed-a').json()] == ['second', 'first']
    assert client.get('/api/events?world=seed-b').json() == []
    assert client.get('/api/chests?world=seed-b').json()[0]['items'] == {'bread': 3}


def test_logs_are_merged_newest_first_with_stack_traces(client, tmp_path, monkeypatch):
    monkeypatch.setattr(monitoring, 'LOG_DIR', tmp_path)
    local = datetime.fromtimestamp(1_790_000_000).strftime('%Y-%m-%d %H:%M:%S')
    later = datetime.fromtimestamp(1_790_000_005, UTC).strftime('%Y-%m-%dT%H:%M:%S')
    (tmp_path / 'agent.log').write_text(f'cut off line\n{local},100 INFO app.main: started\n')
    (tmp_path / 'bot.log').write_text(f'{later}.000Z ERROR bot: Error: boom\n    at foo (bar.js:1)\n')
    bot, started = client.get('/api/logs').json()
    assert bot['text'] == 'Error: boom\n    at foo (bar.js:1)' and bot['source'] == 'bot'
    assert started['at'] == pytest.approx(1_790_000_000.1) and started['logger'] == 'app.main'
    assert client.get('/api/logs?problems=true').json() == [bot]
    assert client.get('/api/logs?source=agent&search=START').json() == [started]


def test_polling_stays_out_of_the_access_log():
    def access(path, status):
        return logging.makeLogRecord({'args': ('127.0.0.1:1', 'GET', path, '1.1', status)})

    assert not not_polling(access('/api/status', 200))
    assert not_polling(access('/api/status', 500)) and not_polling(access('/chat', 200))
