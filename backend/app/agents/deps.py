"""What each agent run gets: who is talking, the bot's state, and the stores of the world it is in."""
from dataclasses import dataclass, field

from app.schemas.chat import BotAction, BotState
from app.services.chests import ChestStore, get_chest_store
from app.services.journal import Journal, get_journal
from app.services.places import PlaceStore, get_place_store


@dataclass
class ChatDeps:
    username: str
    # None when the bot didn't send its state (e.g. an older bot or a test request).
    state: BotState | None = None
    actions: list[BotAction] = field(default_factory=list)
    # The saved places of the world the bot is in; picked from the state's world id unless given.
    places: PlaceStore = None  # type: ignore[assignment]
    # What's in the chests of that world, as of the bot's last look.
    chests: ChestStore = None  # type: ignore[assignment]
    # Notes the player asked to keep, and what has happened in that world.
    journal: Journal = None  # type: ignore[assignment]

    def __post_init__(self) -> None:
        world_id = self.state.world_id if self.state else None
        if self.places is None:
            self.places = get_place_store(world_id)
        if self.chests is None:
            self.chests = get_chest_store(world_id)
        if self.journal is None:
            self.journal = get_journal(world_id)
