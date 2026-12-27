"""The Postgres database: the engine, its sessions, and creating a database for tests and scripts.

Only dependencies, the chat service and the agent's tools open sessions (from a SessionFactory they are
handed). The other services take an open one.
"""

from sqlalchemy import create_engine, text
from sqlalchemy.engine import URL, make_url
from sqlalchemy.ext.asyncio import AsyncEngine, AsyncSession, async_sessionmaker, create_async_engine

from app.core.config import get_settings


def database_url(url: str) -> URL:
    """The URL with the psycopg driver. DATABASE_URL stays a plain postgresql:// URL so psql can use it too."""
    parsed = make_url(url)
    if parsed.drivername in ('postgresql', 'postgres'):
        parsed = parsed.set(drivername='postgresql+psycopg')
    return parsed


# Creating the engine doesn't connect; the first query does. With the database down, fail quickly:
# the bot is waiting for an answer.
engine: AsyncEngine = create_async_engine(
    database_url(get_settings().database_url), pool_pre_ping=True, connect_args={'connect_timeout': 5}
)

type SessionFactory = async_sessionmaker[AsyncSession]

# Use as `async with SessionLocal() as db:`.
SessionLocal: SessionFactory = async_sessionmaker(engine, expire_on_commit=False)


def create_database(url: str) -> None:
    """Create the database the URL names if it isn't there (for tests and scripts/replay.py)."""
    target = database_url(url)
    admin = create_engine(target.set(database='postgres'), isolation_level='AUTOCOMMIT')
    try:
        with admin.connect() as conn:
            if not conn.scalar(text('SELECT 1 FROM pg_database WHERE datname = :name'), {'name': target.database}):
                conn.execute(text(f'CREATE DATABASE "{target.database}"'))
    finally:
        admin.dispose()
