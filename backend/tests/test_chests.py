from types import SimpleNamespace

import pytest
from fastapi.testclient import TestClient
from pydantic_ai.exceptions import ModelRetry

from app.agents.deps import ChatDeps
from app.tools import check_chests, find_item, sort_chests, store_items, take_items
from app.main import app
from app.schemas.chat import BotAction
from app.databases.session import SessionLocal
from app.schemas.world import Chest, Place
from app.services import chests, places
from app.services.chests import item_matches
from tests.test_world import make_state


WORLD = 'seed-test'


def ctx(**state):
    return SimpleNamespace(deps=ChatDeps(username='Steve', sessions=SessionLocal, state=make_state(world_id=WORLD, **state)))


@pytest.fixture
async def home(db):
    await places.save_place(db, WORLD, Place(name='home', x=1, y=64, z=2, dimension='overworld'))


@pytest.mark.anyio
async def test_chests_keep_the_latest_look(db):
    for x, z, items in ((1, 2, {'cobblestone': 64}), (1, 2, {'iron_ingot': 5}), (9, 9, {'raw_iron': 20})):
        await chests.save_chest(db, WORLD, Chest(x=x, y=64, z=z, dimension='overworld', items=items))
    [first, second] = await chests.list_chests(db, WORLD)
    assert first.items == {'iron_ingot': 5}, 'same spot replaces the old contents'
    assert first.seen_at > 0
    assert [c.x for c, _ in await chests.find_item(db, WORLD, 'iron')] == [9, 1], 'most first'
    assert await chests.count_chests(db, WORLD) == 2


def test_item_names_match_the_way_players_say_them():
    assert item_matches('iron_ingot', 'iron')
    assert item_matches('raw_iron', 'iron')
    assert item_matches('oak_log', 'oak log')
    assert item_matches('spruce_planks', 'planks')
    assert not item_matches('cobblestone', 'stone')


@pytest.mark.anyio
async def test_find_item_answers_from_memory(db):
    c = ctx()
    assert 'not looked in any chests' in await find_item(c, item='iron')
    await chests.save_chest(db, WORLD, Chest(x=10, y=64, z=-3, dimension='overworld', items={'iron_ingot': 12, 'cobblestone': 30}))
    answer = await find_item(c, item='iron')
    assert '12 iron_ingot' in answer and '(10, 64, -3)' in answer and '0 blocks away' in answer
    assert 'No diamond' in await find_item(c, item='diamond')


@pytest.mark.anyio
async def test_storage_tools_queue_actions(home):
    c = ctx()
    await store_items(c)
    await store_items(c, item='cobblestone', count=32, place='home')
    await take_items(c, item='iron', count=10)
    await check_chests(c, place='home')
    await sort_chests(c)
    with pytest.raises(ModelRetry, match='No saved place'):
        await take_items(c, item='iron', place='castle')
    assert c.deps.actions == [
        BotAction(type='store', item='everything'),
        BotAction(type='store', item='cobblestone', count=32, x=1, y=64, z=2, label='home'),
        BotAction(type='take', item='iron', count=10),
        BotAction(type='inspect', x=1, y=64, z=2, label='home'),
        BotAction(type='sort'),
    ]


def test_bot_reports_and_fetches_chests():
    client = TestClient(app)
    chest = {'x': 1, 'y': 64, 'z': 2, 'dimension': 'overworld', 'items': {'bread': 3}}
    assert client.post('/chests?world=seed-a', json=chest).status_code == 200
    assert client.get('/chests?world=seed-a').json()[0]['items'] == {'bread': 3}
    assert client.get('/chests?world=seed-b').json() == []
    assert client.delete('/chests?world=seed-a&x=1&y=64&z=2&dimension=overworld').status_code == 200
    assert client.get('/chests?world=seed-a').json() == []


@pytest.mark.anyio
async def test_progression_tools_queue_actions(home):
    from app.tools import (
        build_nether_portal, enter_portal, mine_for, throw_ender_eye, trade_with_villager, villager_trades,
    )

    c = ctx()
    mine_for(c, ore='diamond', count=3)
    await build_nether_portal(c)
    await build_nether_portal(c, place='home')
    enter_portal(c)
    throw_ender_eye(c)
    villager_trades(c)
    trade_with_villager(c, item='bread', count=6)
    assert c.deps.actions == [
        BotAction(type='mine', item='diamond', count=3),
        BotAction(type='portal', username='Steve'),
        BotAction(type='portal', username='Steve', x=1, y=64, z=2, label='home'),
        BotAction(type='enter_portal'),
        BotAction(type='throw_eye'),
        BotAction(type='trades'),
        BotAction(type='trade', item='bread', count=6),
    ]
