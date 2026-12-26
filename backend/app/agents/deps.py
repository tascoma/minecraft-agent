"""What each agent run gets: who is talking, the bot's state, and a way to open database sessions."""
from dataclasses import dataclass, field

from app.databases.session import SessionFactory
from app.schemas.chat import BotAction, BotState


@dataclass
class ChatDeps:
    username: str
    # Each tool call opens its own short session: tools can run at the same time, and a session can't be shared.
    sessions: SessionFactory
    # None when the bot didn't send its state (e.g. an older bot or a test request).
    state: BotState | None = None
    actions: list[BotAction] = field(default_factory=list)

    @property
    def world_id(self) -> str:
        """The world whose places, chests and journal the tools use; '' when the bot didn't say."""
        return (self.state.world_id if self.state else None) or ''
