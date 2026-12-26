"""What's in each chest the bot has opened, per world.

The bot sends a chest's contents every time it opens one, so this is as fresh as the bot's last visit;
players can change a chest in between.
"""

import time
from datetime import UTC, datetime

from sqlalchemy import delete, func, select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.ext.asyncio import AsyncSession

from app.models import ChestRow
from app.schemas.chat import Position
from app.schemas.world import Chest


def item_matches(name: str, wanted: str) -> bool:
    """"iron" finds iron_ingot and raw_iron; "oak log" finds oak_log; "planks" any planks."""
    wanted = wanted.lower().strip().replace(' ', '_').removeprefix('minecraft:')
    return name == wanted or wanted in name.split('_') or name.startswith(f'{wanted}_') or name.endswith(f'_{wanted}')


def distance(chest: Chest, pos: Position) -> float:
    return ((chest.x - pos.x) ** 2 + (chest.y - pos.y) ** 2 + (chest.z - pos.z) ** 2) ** 0.5


async def list_chests(db: AsyncSession, world_id: str) -> list[Chest]:
    """In the order they were first opened."""
    rows = await db.scalars(select(ChestRow).where(ChestRow.world_id == world_id).order_by(ChestRow.id))
    return [
        Chest(x=r.x, y=r.y, z=r.z, dimension=r.dimension, items=r.items, seen_at=r.seen_at.timestamp()) for r in rows
    ]


async def count_chests(db: AsyncSession, world_id: str) -> int:
    return await db.scalar(select(func.count()).select_from(ChestRow).where(ChestRow.world_id == world_id))


async def find_item(db: AsyncSession, world_id: str, item: str) -> list[tuple[Chest, dict[str, int]]]:
    """Chests holding something matching `item`, with the matching items, most first."""
    found = []
    for chest in await list_chests(db, world_id):
        matching = {name: n for name, n in chest.items.items() if item_matches(name, item)}
        if matching:
            found.append((chest, matching))
    return sorted(found, key=lambda f: -sum(f[1].values()))


async def save_chest(db: AsyncSession, world_id: str, chest: Chest) -> None:
    """Remember a look inside a chest, replacing what was there before."""
    looked = {'items': chest.items, 'seen_at': datetime.fromtimestamp(chest.seen_at or time.time(), UTC)}
    await db.execute(
        insert(ChestRow)
        .values(world_id=world_id, dimension=chest.dimension, x=chest.x, y=chest.y, z=chest.z, **looked)
        .on_conflict_do_update(index_elements=['world_id', 'dimension', 'x', 'y', 'z'], set_=looked)
    )
    await db.commit()


async def remove_chest(db: AsyncSession, world_id: str, x: int, y: int, z: int, dimension: str) -> None:
    await db.execute(
        delete(ChestRow).where(
            ChestRow.world_id == world_id,
            ChestRow.dimension == dimension,
            ChestRow.x == x,
            ChestRow.y == y,
            ChestRow.z == z,
        )
    )
    await db.commit()
