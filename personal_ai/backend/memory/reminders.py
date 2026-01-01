from __future__ import annotations

from datetime import datetime, timedelta
from typing import List

from personal_ai.backend.vectorstore.memory_store import MemoryStore, MemoryEvent


class ReminderEngine:
    """Creates and retrieves reminders from structured memory."""

    def __init__(self, store: MemoryStore):
        self.store = store

    def create_reminder(
        self,
        description: str,
        due_date: datetime,
        category: str = "REMINDER",
        source: str = "system",
        confidence: float = 0.9,
        metadata: dict | None = None,
    ) -> None:
        event = MemoryEvent(
            category=category,
            description=description,
            date=due_date.isoformat(),
            confidence=confidence,
            source=source,
            metadata=metadata,
        )
        self.store.add_event(event)

    def upcoming(self, days: int = 30) -> List[MemoryEvent]:
        return self.store.upcoming(days=days)

