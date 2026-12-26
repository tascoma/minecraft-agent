from typing import Annotated

from fastapi import Depends


def get_world_id(world: str = '') -> str:
    """The world a request is about, from `?world=`. Without it (an older bot) it is one shared set."""
    return world


WorldId = Annotated[str, Depends(get_world_id)]
