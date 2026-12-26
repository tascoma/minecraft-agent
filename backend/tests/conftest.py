import os

# A gateway key for building the model; tests never call it (see ALLOW_MODEL_REQUESTS below). The key
# has to name a region, as real ones do.
os.environ.setdefault('PYDANTIC_AI_GATEWAY_API_KEY', 'pylf_v1_us_test')
# Before the app reads its settings: tests never send traces, even with a token in .env.
os.environ['LOGFIRE_TOKEN'] = ''
# Never the real database: every test starts by emptying this one.
TEST_DATABASE_URL = os.environ.get('TEST_DATABASE_URL', 'postgresql://localhost:5432/minecraft_agent_test')
os.environ['DATABASE_URL'] = TEST_DATABASE_URL

import pytest  # noqa: E402
from pydantic_ai import models  # noqa: E402
from sqlalchemy import create_engine, text  # noqa: E402
from sqlalchemy.exc import OperationalError  # noqa: E402
from sqlalchemy.ext.asyncio import create_async_engine  # noqa: E402
from sqlalchemy.pool import NullPool  # noqa: E402

from app.databases.session import SessionLocal, create_database, database_url  # noqa: E402
from app.models import Base  # noqa: E402
from app.services.memory import memory  # noqa: E402

# A test that forgets to replace the model fails instead of calling a real one.
models.ALLOW_MODEL_REQUESTS = False

# Unpooled: each TestClient request and async test has its own event loop, and a connection can't move between loops.
SessionLocal.configure(bind=create_async_engine(database_url(TEST_DATABASE_URL), poolclass=NullPool))
# For setting up and emptying the tables.
engine = create_engine(database_url(TEST_DATABASE_URL))


@pytest.fixture
def anyio_backend():
    """Async tests (marked `anyio`) run on asyncio only, as the app does."""
    return 'asyncio'


@pytest.fixture
async def db():
    async with SessionLocal() as session:
        yield session


@pytest.fixture(autouse=True)
def fresh_conversation_memory():
    """Each test starts with no remembered conversations."""
    memory._conversations.clear()


@pytest.fixture(scope='session', autouse=True)
def database():
    """The test database, with the current tables."""
    assert engine.url.database.endswith('_test'), 'tests empty their database, so its name has to end in _test'
    try:
        create_database(TEST_DATABASE_URL)
    except OperationalError as exc:
        pytest.exit(f'The tests need Postgres running ({TEST_DATABASE_URL}): {exc}', returncode=1)
    Base.metadata.drop_all(engine)
    Base.metadata.create_all(engine)


@pytest.fixture(autouse=True)
def empty_tables(database):
    """Each test starts with nothing saved."""
    with engine.begin() as db:
        db.execute(text('TRUNCATE ' + ', '.join(Base.metadata.tables) + ' RESTART IDENTITY'))
