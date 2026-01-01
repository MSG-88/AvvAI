from __future__ import annotations

from dataclasses import dataclass


@dataclass
class Plan:
    action: str
    detail: str = ""


class Planner:
    """Tiny heuristic planner to decide how to route a request."""

    def decide(self, user_message: str) -> Plan:
        lower = user_message.lower()
        if "brief" in lower or "morning update" in lower:
            return Plan(action="briefing", detail="daily briefing")
        if "reminder" in lower or "upcoming" in lower or "deadline" in lower:
            return Plan(action="reminders", detail="surface reminders")
        if "sync gmail" in lower:
            return Plan(action="sync_gmail")
        if "sync drive" in lower:
            return Plan(action="sync_drive")
        if "memory" in lower or "remember" in lower:
            return Plan(action="memory_query")
        return Plan(action="chat_with_rag")

