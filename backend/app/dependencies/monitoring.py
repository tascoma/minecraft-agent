from typing import Annotated

from fastapi import Depends

from app.services.monitoring import LiveStatus, live


def get_live_status() -> LiveStatus:
    """The bot's latest report, shared by every request."""
    return live


Live = Annotated[LiveStatus, Depends(get_live_status)]
