#!/usr/bin/env python3
"""Copy what the agent remembered in JSON files (backend/data/) into the database, once.

    cd backend && uv run alembic upgrade head && uv run python scripts/import-json-data.py

Also fills the dashboard's run history from the `run {json}` lines in backend/logs/agent.log*. Safe to
run again: anything already in the database stays as it is. Leaves the files alone.
"""
import asyncio
import importlib.util
import json
import re
import sys
from datetime import datetime
from pathlib import Path

BACKEND = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(BACKEND))

from sqlalchemy import select  # noqa: E402
from sqlalchemy.ext.asyncio import AsyncSession  # noqa: E402

from app.databases.session import SessionLocal  # noqa: E402
from app.models import RunRow  # noqa: E402
from app.schemas.world import Chest, Event, Note, Place  # noqa: E402
from app.services import chests, journal, places  # noqa: E402
from app.services.runlog import run_row, save_runs  # noqa: E402


def load(path: Path) -> list[dict]:
    """The records in a file: a list, or a dict of them by key."""
    data = json.loads(path.read_text()) if path.exists() else []
    return list(data.values()) if isinstance(data, dict) else data


async def import_world(db: AsyncSession, folder: Path, world_id: str) -> dict[str, int]:
    added = dict.fromkeys(('places', 'chests', 'notes', 'events'), 0)

    for place in (Place(**p) for p in load(folder / 'places.json')):
        if await places.get_place(db, world_id, place.name) is None:
            await places.save_place(db, world_id, place)
            added['places'] += 1

    known = {(c.dimension, c.x, c.y, c.z) for c in await chests.list_chests(db, world_id)}
    for chest in (Chest(**c) for c in load(folder / 'chests.json')):
        if (chest.dimension, chest.x, chest.y, chest.z) not in known:
            await chests.save_chest(db, world_id, chest)
            added['chests'] += 1

    noted = {n.text.lower() for n in await journal.list_notes(db, world_id)}
    for note in (Note(**n) for n in load(folder / 'notes.json')):
        if note.text.lower() not in noted:
            await journal.save_note(db, world_id, note)
            added['notes'] += 1

    recorded = {(round(e.at, 3), e.text) for e in await journal.list_events(db, world_id)}
    for event in (Event(**e) for e in load(folder / 'journal.json')):
        if (round(event.at, 3), event.text) not in recorded:
            await journal.save_event(db, world_id, event)
            added['events'] += 1
    return added


async def import_runs(db: AsyncSession) -> int:
    spec = importlib.util.spec_from_file_location('token_report', BACKEND / 'scripts' / 'token-report.py')
    token_report = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(token_report)
    records = token_report.read_runs(sorted((BACKEND / 'logs').glob('agent.log*')))
    # Log lines have whole seconds; rows saved by the running backend are more exact.
    saved = {(int(r.at.timestamp()), r.kind, r.username, r.input_tokens) for r in await db.scalars(select(RunRow))}
    new = []
    for record in records:
        at = datetime.fromisoformat(record['at']).astimezone()
        if (int(at.timestamp()), record['kind'], record['user'], record['input']) not in saved:
            new.append(run_row(record, at=at))
    await save_runs(db, new)
    return len(new)


async def main() -> None:
    data = BACKEND / 'data'
    folders = [(data, '')] + [(f, f.name) for f in sorted((data / 'worlds').glob('*')) if f.is_dir()]
    async with SessionLocal() as db:
        for folder, world_id in folders:
            if not any(folder.glob('*.json')):
                continue
            added = await import_world(db, folder, world_id)
            print(f'{world_id or "no world id"}: added', ', '.join(f'{n} {what}' for what, n in added.items()))
            # An id with characters like ":" got a folder name that differs from it (see git history of
            # app/services/files.py), and the id can't be read back from the folder.
            if re.search(r'-[0-9a-f]{8}$', world_id):
                print('  This may not be the world\'s exact id. If the bot logs another ("world: ..."), update world_id in the database.')
        print(f'agent runs from the logs: added {await import_runs(db)}')


if __name__ == '__main__':
    asyncio.run(main())
