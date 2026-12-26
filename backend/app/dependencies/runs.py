import logging
from collections.abc import AsyncIterator
from typing import Annotated

from fastapi import Depends
from sqlalchemy.exc import SQLAlchemyError

from app.dependencies.db import Sessions
from app.models import RunRow
from app.services import runlog

logger = logging.getLogger(__name__)


async def get_runs(sessions: Sessions) -> AsyncIterator[list[RunRow]]:
    """Collects the runs a request makes and saves them once its reply is sent (or it failed), so a slow
    or missing database never delays "stop"."""
    runs: list[RunRow] = []
    try:
        yield runs
    finally:
        if runs:
            try:
                async with sessions() as db:
                    await runlog.save_runs(db, runs)
            except SQLAlchemyError as exc:
                logger.warning('could not save the run to the database: %s', exc)


Runs = Annotated[list[RunRow], Depends(get_runs)]
