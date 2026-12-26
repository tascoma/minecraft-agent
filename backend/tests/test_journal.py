import time
from types import SimpleNamespace

import pytest
from fastapi.testclient import TestClient

from app.agents.agent import notes, recent_events
from app.agents.deps import ChatDeps
from app.databases.session import SessionLocal
from app.main import app
from app.schemas.world import Event, Note
from app.services import journal
from app.services.journal import MAX_NOTES, ago
from app.tools import forget_note, recall, remember_note
from tests.test_world import make_state

WORLD = 'seed-test'


def ctx():
    return SimpleNamespace(deps=ChatDeps(username='Steve', sessions=SessionLocal, state=make_state(world_id=WORLD)))


@pytest.mark.anyio
async def test_notes_are_kept_shown_and_forgotten():
    c = ctx()
    await remember_note(c, note='Steve likes the base tidy')
    await remember_note(c, note='The mine floods when it rains')
    await remember_note(c, note='steve likes the base tidy')  # same note again: kept once
    assert await notes(c) == (
        'Things you were asked to remember (newest last):\n'
        '- Steve: The mine floods when it rains\n- Steve: steve likes the base tidy'
    )
    assert 'Forgot: The mine floods' in await forget_note(c, about='the mine flooding')
    assert 'No note' in await forget_note(c, about='dragons')
    assert 'mine' not in await notes(c)


@pytest.mark.anyio
async def test_recent_events_and_recall(db):
    c = ctx()
    now = time.time()
    for text, minutes in (
        ('getting 20 cobblestone: Got 20 cobblestone.', 4 * 60 + 5),
        ('died at (10, 64, -3) in the overworld', 5),
        ('went to the Nether', 2),
    ):
        await journal.save_event(db, WORLD, Event(kind='job', text=text, at=now - minutes * 60 - 1))
    shown = await recent_events(c)
    assert 'cobblestone' not in shown, 'only the last 3 hours'
    assert shown.endswith('- 5 min ago: died at (10, 64, -3) in the overworld\n- 2 min ago: went to the Nether')
    assert '4 h ago: getting 20 cobblestone' in await recall(c, about='cobblestone')
    assert 'Nothing about' in await recall(c, about='diamonds')


def test_ago_reads_naturally():
    assert ago(100, 120) == 'just now'
    assert ago(0, 600) == '10 min ago'
    assert ago(0, 3 * 3600) == '3 h ago'
    assert ago(0, 3 * 86400) == '3 days ago'


@pytest.mark.anyio
async def test_bot_reports_events(db):
    client = TestClient(app)
    assert client.post('/events?world=seed-a', json={'kind': 'job', 'text': 'Built the shelter.'}).status_code == 200
    [event] = await journal.list_events(db, 'seed-a')
    assert event.text == 'Built the shelter.' and event.at > 0


@pytest.mark.anyio
async def test_only_the_newest_notes_are_kept(db):
    for i in range(MAX_NOTES + 2):
        await journal.save_note(db, WORLD, Note(text=f'note {i}', by='Steve'))
    assert [n.text for n in await journal.list_notes(db, WORLD)] == [f'note {i}' for i in range(2, MAX_NOTES + 2)]
