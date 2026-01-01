from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from typing import Optional


@dataclass
class Reminder:
    title: str
    due_date: datetime
    category: str = "GENERAL"
    confidence: float = 1.0
    source: str = "system"
    metadata: Optional[dict] = None


@dataclass
class SpendingEvent:
    description: str
    amount: float
    currency: str
    date: datetime
    merchant: Optional[str] = None
    source: str = "email"
    confidence: float = 0.8
