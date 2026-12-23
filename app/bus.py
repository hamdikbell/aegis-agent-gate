from datetime import datetime, timezone
from typing import Any, Callable

from pydantic import BaseModel, Field


class Message(BaseModel):
    sender: str
    recipient: str
    kind: str
    payload: dict[str, Any] = Field(default_factory=dict)
    at: str = Field(default_factory=lambda: datetime.now(timezone.utc).isoformat())


class Bus:
    """Every message between agents goes through here and is kept."""

    def __init__(self) -> None:
        self.log: list[Message] = []
        self.on_step: Callable[[str], None] | None = None

    def step(self, name: str) -> None:
        """Announce which stage is running now (display only, no effect on results)."""
        if self.on_step:
            self.on_step(name)

    def send(self, sender: str, recipient: str, kind: str, **payload: Any) -> Message:
        message = Message(sender=sender, recipient=recipient, kind=kind, payload=payload)
        self.log.append(message)
        return message

    def inbox(self, recipient: str, kind: str | None = None) -> list[Message]:
        return [m for m in self.log
                if m.recipient == recipient and (kind is None or m.kind == kind)]

    def export(self) -> list[dict]:
        return [m.model_dump() for m in self.log]