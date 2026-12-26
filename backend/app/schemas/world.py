"""What the agent remembers about a world: places, chests, notes and events."""

from pydantic import BaseModel, ConfigDict


class Place(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    name: str
    x: int
    y: int
    z: int
    dimension: str


class Chest(BaseModel):
    x: int
    y: int
    z: int
    dimension: str
    # Item name -> total count.
    items: dict[str, int] = {}
    # Unix time of the bot's last look inside.
    seen_at: float = 0.0


class Note(BaseModel):
    text: str
    # Who said it, so "I" in a note can be read correctly later.
    by: str
    at: float = 0.0


class Event(BaseModel):
    """Something that happened, as the bot reported it."""

    # 'job', 'death', 'travel', 'join', ...
    kind: str
    text: str
    at: float = 0.0
