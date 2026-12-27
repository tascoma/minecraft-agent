"""Named places the player has asked the bot to remember, per world."""

from sqlalchemy import delete, select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.ext.asyncio import AsyncSession

from app.models import PlaceRow
from app.schemas.chat import ProtectedSpot
from app.schemas.world import Place


def normalize(name: str) -> str:
    """Names match regardless of case, spacing and a leading "the", so "The Mine" finds "mine"."""
    name = ' '.join(name.lower().split())
    return name.removeprefix('the ')


async def list_places(db: AsyncSession, world_id: str) -> list[Place]:
    """Oldest first."""
    rows = await db.scalars(select(PlaceRow).where(PlaceRow.world_id == world_id).order_by(PlaceRow.id))
    return [Place.model_validate(row) for row in rows]


async def get_place(db: AsyncSession, world_id: str, name: str) -> Place | None:
    row = await db.scalar(select(PlaceRow).where(PlaceRow.world_id == world_id, PlaceRow.key == normalize(name)))
    return Place.model_validate(row) if row else None


async def save_place(db: AsyncSession, world_id: str, place: Place) -> None:
    """Remember a place, replacing any with the same name."""
    values = place.model_dump()
    await db.execute(
        insert(PlaceRow)
        .values(world_id=world_id, key=normalize(place.name), **values)
        .on_conflict_do_update(index_elements=['world_id', 'key'], set_=values)
    )
    await db.commit()


async def remove_place(db: AsyncSession, world_id: str, name: str) -> bool:
    """False when there was no such place."""
    result = await db.execute(delete(PlaceRow).where(PlaceRow.world_id == world_id, PlaceRow.key == normalize(name)))
    await db.commit()
    return result.rowcount > 0


async def protected_spots(db: AsyncSession, world_id: str) -> list[ProtectedSpot]:
    """Every saved place, as the zones the bot keeps clear of digging and building."""
    return [
        ProtectedSpot(x=p.x, y=p.y, z=p.z, dimension=p.dimension) for p in await list_places(db, world_id)
    ]
