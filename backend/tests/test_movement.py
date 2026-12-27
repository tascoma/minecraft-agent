from types import SimpleNamespace

import pytest
from pydantic_ai.exceptions import ModelRetry

from app.agents.agent import saved_places
from app.agents.deps import ChatDeps
from app.tools import (
    collect,
    make_item,
    come_here,
    forget_place,
    give_items,
    go_to,
    go_to_place,
    recover_items,
    save_place,
    stay_here,
    teleport_to_player,
)
from app.schemas.chat import BotAction, ProtectedSpot
from app.databases.session import SessionLocal
from app.schemas.world import Place
from app.services import places
from tests.test_world import make_state


WORLD = 'seed-test'


def ctx(**state_overrides):
    """Tools only use ctx.deps, so a stand-in context is enough to call them directly."""
    return SimpleNamespace(deps=ChatDeps(username='Steve', sessions=SessionLocal, state=make_state(world_id=WORLD, **state_overrides)))


@pytest.mark.anyio
async def test_places_round_trip(db):
    await places.save_place(db, WORLD, Place(name='Home', x=1, y=64, z=2, dimension='overworld'))
    await places.save_place(db, WORLD, Place(name='The Mine', x=5, y=12, z=9, dimension='overworld'))
    # Names match regardless of case and a leading "the".
    assert (await places.get_place(db, WORLD, 'home')).x == 1
    assert (await places.get_place(db, WORLD, 'mine')).name == 'The Mine'
    await places.save_place(db, WORLD, Place(name='home', x=7, y=70, z=8, dimension='overworld'))
    async with SessionLocal() as other:
        assert [p.x for p in await places.list_places(other, WORLD)] == [7, 5], 'saved for other sessions too'
    assert await places.remove_place(db, WORLD, 'HOME')
    assert not await places.remove_place(db, WORLD, 'home')
    assert await places.get_place(db, WORLD, 'home') is None


def test_movement_tools_queue_actions():
    c = ctx()
    stay_here(c)
    come_here(c)
    go_to(c, x=10, z=-20)
    go_to(c, x=10, z=-20, y=70)
    teleport_to_player(c)
    recover_items(c)
    assert c.deps.actions == [
        BotAction(type='stay'),
        BotAction(type='come', username='Steve'),
        BotAction(type='goto', x=10, z=-20),
        BotAction(type='goto', x=10, y=70, z=-20),
        BotAction(type='teleport', username='Steve'),
        BotAction(type='recover'),
    ]


@pytest.mark.anyio
async def test_save_place_uses_player_position_when_visible(db):
    c = ctx(player_position={'x': 20, 'y': 65, 'z': 30}, player_distance=5)
    assert 'their position' in await save_place(c, 'home')
    assert await places.get_place(db, WORLD, 'home') == Place(name='home', x=20, y=65, z=30, dimension='overworld')

    # Can't see the player: fall back to the bot's own position.
    await save_place(ctx(), 'camp')
    assert [(p.x, p.z) for p in await places.list_places(db, WORLD)] == [(20, 30), (10, -3)]


@pytest.mark.anyio
async def test_go_to_place(db):
    await places.save_place(db, WORLD, Place(name='home', x=20, y=65, z=30, dimension='overworld'))
    await places.save_place(db, WORLD, Place(name='fortress', x=1, y=70, z=1, dimension='the_nether'))
    c = ctx()

    await go_to_place(c, 'Home')
    assert c.deps.actions == [BotAction(type='goto', x=20, y=65, z=30, label='home')]
    # Mistakes it can't carry out go back to the model as a retry, not as a finished action.
    with pytest.raises(ModelRetry, match='fortress is in the Nether, but you are in the Overworld.'):
        await go_to_place(c, 'fortress')
    with pytest.raises(ModelRetry, match='No saved place called "castle". Saved places: home, fortress.'):
        await go_to_place(c, 'castle')
    assert len(c.deps.actions) == 1

    assert await forget_place(c, 'home') == 'Forgot "home".'
    assert await forget_place(c, 'home') == 'No saved place called "home".'


@pytest.mark.anyio
async def test_saved_places_in_instructions(db):
    c = ctx()
    assert await saved_places(c) == 'No saved places yet.'
    await places.save_place(db, WORLD, Place(name='home', x=10, y=64, z=27, dimension='overworld'))
    await places.save_place(db, WORLD, Place(name='fortress', x=1, y=70, z=1, dimension='the_nether'))
    assert await saved_places(c) == (
        'Saved places: home at (10, 64, 27), 30 blocks away; fortress at (1, 70, 1) in the Nether.'
    )


def test_collect_and_give_actions():
    c = ctx()
    collect(c, item='cobblestone', count=20)
    give_items(c, item='coal')
    give_items(c, item='oak_log', count=5)
    assert c.deps.actions == [
        BotAction(type='collect', item='cobblestone', count=20),
        BotAction(type='give', username='Steve', item='coal'),
        BotAction(type='give', username='Steve', item='oak_log', count=5),
    ]


@pytest.mark.anyio
async def test_saved_places_become_protected_spots(db):
    await places.save_place(db, WORLD, Place(name='home', x=20, y=65, z=30, dimension='overworld'))
    assert await places.protected_spots(db, WORLD) == [ProtectedSpot(x=20, y=65, z=30, dimension='overworld')]


def test_make_action():
    c = ctx()
    make_item(c, item='stone_pickaxe')
    make_item(c, item='torch', count=8)
    assert c.deps.actions == [
        BotAction(type='make', item='stone_pickaxe', count=1),
        BotAction(type='make', item='torch', count=8),
    ]


@pytest.mark.anyio
async def test_places_are_kept_per_world(db):
    await places.save_place(db, 'seed-a', Place(name='home', x=1, y=64, z=1, dimension='overworld'))
    assert await places.list_places(db, 'seed-b') == []
    assert await places.list_places(db, '') == []
    assert [p.name for p in await places.list_places(db, 'seed-a')] == ['home']


def test_attack_queues_an_action():
    from app.tools import attack

    c = ctx()
    attack(c, target='zombie')
    attack(c)
    assert c.deps.actions == [BotAction(type='attack', target='zombie'), BotAction(type='attack')]


@pytest.mark.anyio
async def test_guard_a_saved_place_or_where_the_player_is(db):
    from app.tools import guard_area

    await places.save_place(db, WORLD, Place(name='home', x=1, y=64, z=2, dimension='overworld'))
    c = ctx(player_position={'x': 5, 'y': 70, 'z': 6})
    await guard_area(c, place='Home')
    await guard_area(c)
    with pytest.raises(ModelRetry, match='No saved place'):
        await guard_area(c, place='castle')
    assert c.deps.actions == [
        BotAction(type='guard', x=1, y=64, z=2, label='home'),
        BotAction(type='guard', x=5, y=70, z=6),
    ]


def test_farming_tools_queue_actions():
    from app.tools import breed_animals, go_fishing, harvest_crops, hunt, plant_crops, shear_sheep

    c = ctx()
    hunt(c, animal='cow', count=3)
    harvest_crops(c)
    plant_crops(c, crop='carrots', count=8)
    breed_animals(c, animal='sheep')
    go_fishing(c, count=2)
    shear_sheep(c)
    assert c.deps.actions == [
        BotAction(type='hunt', target='cow', count=3),
        BotAction(type='harvest'),
        BotAction(type='plant', target='carrots', count=8),
        BotAction(type='breed', target='sheep'),
        BotAction(type='fish', count=2),
        BotAction(type='shear', count=64),
    ]


@pytest.mark.anyio
async def test_building_tools_queue_actions(db):
    from app.tools import bridge, build_shelter, light_up_area, pillar_up, place_block

    await places.save_place(db, WORLD, Place(name='home', x=1, y=64, z=2, dimension='overworld'))
    c = ctx()
    await build_shelter(c)
    await build_shelter(c, kind='small house', material='wood', place='home')
    await place_block(c, item='chest', place='home')
    await place_block(c, item='torch')
    light_up_area(c, radius=12)
    pillar_up(c, height=3)
    bridge(c, length=8, direction='east')
    with pytest.raises(ModelRetry, match='No saved place'):
        await place_block(c, item='chest', place='castle')
    assert c.deps.actions == [
        BotAction(type='build', target='shelter', username='Steve', x=10, y=64, z=-3),
        BotAction(type='build', target='hut', item='wood', username='Steve', x=1, y=64, z=2, label='home'),
        BotAction(type='place', item='chest', username='Steve', x=1, y=64, z=2, label='home'),
        BotAction(type='place', item='torch', username='Steve'),
        BotAction(type='light', count=12),
        BotAction(type='pillar', count=3),
        BotAction(type='bridge', target='east', count=8, username='Steve'),
    ]
