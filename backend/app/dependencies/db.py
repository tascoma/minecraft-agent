from collections.abc import AsyncIterator
from typing import Annotated

from fastapi import Depends
from sqlalchemy.ext.asyncio import AsyncSession

from app.databases.session import SessionFactory, SessionLocal


def get_sessions() -> SessionFactory:
    """Opens sessions. Tests override this one to swap the database everywhere."""
    return SessionLocal


# For work that outlasts one query, like an agent run: each step opens its own short session, so no
# connection is held while Claude thinks, and tools running at once don't share a session.
Sessions = Annotated[SessionFactory, Depends(get_sessions)]


async def get_db(sessions: Sessions) -> AsyncIterator[AsyncSession]:
    """Yield one session per request. The services commit what they change."""
    async with sessions() as session:
        yield session


# Use in a route as: async def handler(db: DbSession): ...
DbSession = Annotated[AsyncSession, Depends(get_db)]
