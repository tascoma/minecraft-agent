"""Notes the player asks to keep, and the journal of what happened."""
from pydantic_ai import RunContext

from app.agents.deps import ChatDeps
from app.schemas.world import Note
from app.services import journal


async def remember_note(ctx: RunContext[ChatDeps], note: str) -> str:
    """Remember something for good, across sessions: a preference ("I like the base tidy"), a fact
    about the world ("the mine floods"), a promise. Write it so it makes sense later on its own.
    Only when the player asks you to remember something, or tells you something clearly worth keeping.
    """
    async with ctx.deps.sessions() as db:
        await journal.save_note(db, ctx.deps.world_id, Note(text=note, by=ctx.deps.username))
    return f'Remembered: {note}'


async def forget_note(ctx: RunContext[ChatDeps], about: str) -> str:
    """Forget a note you were asked to remember, when the player says it's no longer true."""
    async with ctx.deps.sessions() as db:
        dropped = await journal.remove_notes(db, ctx.deps.world_id, about)
    if not dropped:
        return f'No note about "{about}".'
    return 'Forgot: ' + '; '.join(n.text for n in dropped)


async def recall(ctx: RunContext[ChatDeps], about: str) -> str:
    """Look back through what happened in this world (jobs done, deaths, trips) and your notes, for
    things older than the recent events you're shown: "when did you last die?", "what did we do
    yesterday?", "did you get the diamonds?".
    """
    async with ctx.deps.sessions() as db:
        events = await journal.search_events(db, ctx.deps.world_id, about)
        notes = await journal.list_notes(db, ctx.deps.world_id)
    found = [f'{journal.ago(e.at)}: {e.text}' for e in events]
    notes_found = [n.text for n in notes if set(about.lower().split()) & set(n.text.lower().split())]
    if not found and not notes_found:
        return f'Nothing about "{about}" in your memory.'
    return '\n'.join(found + [f'note: {n}' for n in notes_found])
