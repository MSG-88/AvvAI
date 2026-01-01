from __future__ import annotations

import json
import sqlite3
from contextlib import contextmanager
from dataclasses import asdict, dataclass
from datetime import datetime, timedelta
from pathlib import Path
from typing import Iterable, List, Optional

from personal_ai.backend.config.settings import get_settings, Settings


@dataclass
class MemoryEvent:
    category: str
    description: str
    date: str
    confidence: float = 1.0
    source: str = "system"
    created_at: str = datetime.utcnow().isoformat()
    metadata: Optional[dict] = None


class MemoryStore:
    """Lightweight structured memory using SQLite."""

    def __init__(self, settings: Settings | None = None):
        self.settings = settings or get_settings()
        self.db_path = Path(self.settings.structured_memory_path)
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self._init_db()

    def _init_db(self) -> None:
        with self._connect() as conn:
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS events (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    category TEXT,
                    description TEXT,
                    date TEXT,
                    confidence REAL,
                    source TEXT,
                    created_at TEXT,
                    metadata TEXT
                )
                """
            )

    @contextmanager
    def _connect(self):
        conn = sqlite3.connect(self.db_path)
        try:
            yield conn
        finally:
            conn.commit()
            conn.close()

    def add_event(self, event: MemoryEvent) -> None:
        meta_json = json.dumps(event.metadata or {})
        with self._connect() as conn:
            conn.execute(
                "INSERT INTO events (category, description, date, confidence, source, created_at, metadata) "
                "VALUES (?, ?, ?, ?, ?, ?, ?)",
                (
                    event.category,
                    event.description,
                    event.date,
                    event.confidence,
                    event.source,
                    event.created_at,
                    meta_json,
                ),
            )

    def get_events(self, category: Optional[str] = None, limit: int = 50) -> List[MemoryEvent]:
        query = "SELECT category, description, date, confidence, source, created_at, metadata FROM events"
        params: List[str] = []
        if category:
            query += " WHERE category = ?"
            params.append(category)
        query += " ORDER BY date ASC LIMIT ?"
        params.append(str(limit))
        with self._connect() as conn:
            rows = conn.execute(query, params).fetchall()
        events: List[MemoryEvent] = []
        for row in rows:
            metadata = json.loads(row[6]) if row[6] else {}
            events.append(
                MemoryEvent(
                    category=row[0],
                    description=row[1],
                    date=row[2],
                    confidence=row[3],
                    source=row[4],
                    created_at=row[5],
                    metadata=metadata,
                )
            )
        return events

    def upcoming(self, days: int = 30) -> List[MemoryEvent]:
        now = datetime.utcnow()
        cutoff = now + timedelta(days=days)
        with self._connect() as conn:
            rows = conn.execute(
                "SELECT category, description, date, confidence, source, created_at, metadata "
                "FROM events WHERE date BETWEEN ? AND ? ORDER BY date ASC",
                (now.isoformat(), cutoff.isoformat()),
            ).fetchall()
        events: List[MemoryEvent] = []
        for row in rows:
            metadata = json.loads(row[6]) if row[6] else {}
            events.append(
                MemoryEvent(
                    category=row[0],
                    description=row[1],
                    date=row[2],
                    confidence=row[3],
                    source=row[4],
                    created_at=row[5],
                    metadata=metadata,
                )
            )
        return events

