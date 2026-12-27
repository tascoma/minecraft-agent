"""What the agent remembers about each world. `world_id` is the bot's id for it (the seed hash or
MC_WORLD), or '' for an older bot that doesn't send one."""

from datetime import datetime

from sqlalchemy import Index, String, Text, UniqueConstraint
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base


class PlaceRow(Base):
    __tablename__ = 'places'
    __table_args__ = (UniqueConstraint('world_id', 'key'),)

    id: Mapped[int] = mapped_column(primary_key=True)
    world_id: Mapped[str] = mapped_column(String(200))
    # The name as it is looked up ("The Mine" -> "mine"), so one name means one place.
    key: Mapped[str] = mapped_column(Text)
    name: Mapped[str] = mapped_column(Text)
    x: Mapped[int]
    y: Mapped[int]
    z: Mapped[int]
    dimension: Mapped[str] = mapped_column(String(100))


class ChestRow(Base):
    __tablename__ = 'chests'
    __table_args__ = (UniqueConstraint('world_id', 'dimension', 'x', 'y', 'z'),)

    id: Mapped[int] = mapped_column(primary_key=True)
    world_id: Mapped[str] = mapped_column(String(200))
    dimension: Mapped[str] = mapped_column(String(100))
    x: Mapped[int]
    y: Mapped[int]
    z: Mapped[int]
    # Item name -> total count.
    items: Mapped[dict[str, int]] = mapped_column(JSONB)
    seen_at: Mapped[datetime]


class NoteRow(Base):
    __tablename__ = 'notes'

    id: Mapped[int] = mapped_column(primary_key=True)
    world_id: Mapped[str] = mapped_column(String(200), index=True)
    text: Mapped[str] = mapped_column(Text)
    by: Mapped[str] = mapped_column(String(100))
    at: Mapped[datetime]


class EventRow(Base):
    __tablename__ = 'events'
    __table_args__ = (Index('ix_events_world_id_at', 'world_id', 'at'),)

    id: Mapped[int] = mapped_column(primary_key=True)
    world_id: Mapped[str] = mapped_column(String(200))
    kind: Mapped[str] = mapped_column(String(50))
    text: Mapped[str] = mapped_column(Text)
    at: Mapped[datetime]
