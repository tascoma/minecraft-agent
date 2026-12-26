"""Long-term memory, per world.

- Notes: things the player asked the agent to remember ("I like the base tidy", "the mine is a
  death trap"), saved by the agent with a tool and shown in its instructions on every run.
- Events: what happened, reported by the bot as it goes (jobs finished, deaths, trips to the
  Nether), so the agent knows how a job turned out and can answer "what did you do today?".
"""

import time
from datetime import UTC, datetime

from sqlalchemy import delete, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models import EventRow, NoteRow
from app.schemas.world import Event, Note

# Keep the newest this many notes: the agent sees them all on every run. Older ones are dropped.
MAX_NOTES = 40
# How many events a search looks back through. Every event is kept.
MAX_EVENTS = 2000


def words(text: str) -> set[str]:
    return {w.strip('.,!?"\'').lower() for w in text.split() if len(w) > 2}


def ago(at: float, now: float | None = None) -> str:
    """'just now', '5 min ago', '3 h ago', '2 days ago'."""
    minutes = int(((time.time() if now is None else now) - at) // 60)
    if minutes < 1:
        return 'just now'
    if minutes < 60:
        return f'{minutes} min ago'
    if minutes < 48 * 60:
        return f'{minutes // 60} h ago'
    return f'{minutes // (24 * 60)} days ago'


def when(at: float) -> datetime:
    """A Unix time as the database keeps it; 0 means now."""
    return datetime.fromtimestamp(at or time.time(), UTC)


# --- Notes ------------------------------------------------------------------
async def _note_rows(db: AsyncSession, world_id: str) -> list[NoteRow]:
    return list(await db.scalars(select(NoteRow).where(NoteRow.world_id == world_id).order_by(NoteRow.id)))


def _as_note(row: NoteRow) -> Note:
    return Note(text=row.text, by=row.by, at=row.at.timestamp())


async def list_notes(db: AsyncSession, world_id: str) -> list[Note]:
    """Oldest first."""
    return [_as_note(row) for row in await _note_rows(db, world_id)]


async def save_note(db: AsyncSession, world_id: str, note: Note) -> None:
    # The same note again moves to the end instead of being kept twice.
    others = [n for n in await _note_rows(db, world_id) if n.text.lower() != note.text.lower()]
    kept = [n.id for n in others[-(MAX_NOTES - 1) :]]
    await db.execute(delete(NoteRow).where(NoteRow.world_id == world_id, NoteRow.id.not_in(kept)))
    db.add(NoteRow(world_id=world_id, text=note.text, by=note.by, at=when(note.at)))
    await db.commit()


async def remove_notes(db: AsyncSession, world_id: str, about: str) -> list[Note]:
    """Drop the notes that best match `about` (sharing the most words with it). Returns them."""
    wanted = words(about)
    scored = [(len(wanted & words(n.text)), n) for n in await _note_rows(db, world_id)]
    best = max((score for score, _ in scored), default=0)
    if best == 0:
        return []
    dropped = [n for score, n in scored if score == best]
    await db.execute(delete(NoteRow).where(NoteRow.id.in_([n.id for n in dropped])))
    await db.commit()
    return [_as_note(row) for row in dropped]


# --- Events -----------------------------------------------------------------
async def list_events(
    db: AsyncSession, world_id: str, limit: int = MAX_EVENTS, within_s: float | None = None
) -> list[Event]:
    """The newest `limit` events, newest first; only those of the last `within_s` seconds if given."""
    query = select(EventRow).where(EventRow.world_id == world_id)
    if within_s is not None:
        query = query.where(EventRow.at >= when(time.time() - within_s))
    rows = await db.scalars(query.order_by(EventRow.at.desc(), EventRow.id.desc()).limit(limit))
    return [Event(kind=r.kind, text=r.text, at=r.at.timestamp()) for r in rows]


async def search_events(db: AsyncSession, world_id: str, about: str, limit: int = 8) -> list[Event]:
    """Events sharing words with `about`, newest first."""
    wanted = words(about)
    return [e for e in await list_events(db, world_id) if wanted & words(e.text)][:limit]


async def save_event(db: AsyncSession, world_id: str, event: Event) -> None:
    db.add(EventRow(world_id=world_id, kind=event.kind, text=event.text, at=when(event.at)))
    await db.commit()
