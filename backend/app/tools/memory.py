"""Notes the player asks to keep, and the journal of what happened."""
from pydantic_ai import RunContext

from app.agents.deps import ChatDeps


def remember_note(ctx: RunContext[ChatDeps], note: str) -> str:
    """Remember something for good, across sessions: a preference ("I like the base tidy"), a fact
    about the world ("the mine floods"), a promise. Write it so it makes sense later on its own.
    Only when the player asks you to remember something, or tells you something clearly worth keeping.
    """
    ctx.deps.journal.remember(note, by=ctx.deps.username)
    return f'Remembered: {note}'


def forget_note(ctx: RunContext[ChatDeps], about: str) -> str:
    """Forget a note you were asked to remember, when the player says it's no longer true."""
    dropped = ctx.deps.journal.forget(about)
    if not dropped:
        return f'No note about "{about}".'
    return 'Forgot: ' + '; '.join(n.text for n in dropped)


def recall(ctx: RunContext[ChatDeps], about: str) -> str:
    """Look back through what happened in this world (jobs done, deaths, trips) and your notes, for
    things older than the recent events you're shown: "when did you last die?", "what did we do
    yesterday?", "did you get the diamonds?".
    """
    journal = ctx.deps.journal
    events = journal.search(about)
    found = [f'{journal.ago(e.at)}: {e.text}' for e in events]
    notes_found = [n.text for n in journal.notes() if set(about.lower().split()) & set(n.text.lower().split())]
    if not found and not notes_found:
        return f'Nothing about "{about}" in your memory.'
    return '\n'.join(found + [f'note: {n}' for n in notes_found])
