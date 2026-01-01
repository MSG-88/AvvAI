from __future__ import annotations

import asyncio
from datetime import datetime
from typing import List

from personal_ai.backend.agents.executor import AgentExecutor
from personal_ai.backend.connectors.drive import DriveConnector
from personal_ai.backend.connectors.gmail import GmailConnector
from personal_ai.backend.config.settings import get_settings, Settings


class Scheduler:
    """Background scheduler for polling Gmail/Drive and generating daily briefings."""

    def __init__(
        self,
        gmail: GmailConnector,
        drive: DriveConnector,
        agent: AgentExecutor,
        settings: Settings | None = None,
    ):
        self.settings = settings or get_settings()
        self.gmail = gmail
        self.drive = drive
        self.agent = agent
        self._running = False
        self._tasks: List[asyncio.Task] = []

    async def start(self) -> None:
        if self._running:
            return
        self._running = True
        self._tasks = [
            asyncio.create_task(self._loop(self.gmail.sync, self.settings.gmail_poll_minutes * 60)),
            asyncio.create_task(self._loop(self.drive.sync, self.settings.drive_sync_minutes * 60)),
            asyncio.create_task(self._daily_briefing_loop()),
        ]

    async def stop(self) -> None:
        self._running = False
        for task in self._tasks:
            task.cancel()
        self._tasks = []

    async def _loop(self, coro_func, interval_seconds: int) -> None:
        while self._running:
            try:
                await coro_func()
            except Exception as exc:  # pragma: no cover - background guard
                print(f"[Scheduler] Task error: {exc}")
            await asyncio.sleep(interval_seconds)

    async def _daily_briefing_loop(self) -> None:
        while self._running:
            now = datetime.utcnow()
            if (
                now.hour == self.settings.briefing_hour_utc
                and now.minute >= self.settings.briefing_minute_utc
            ):
                try:
                    await self.agent.generate_briefing()
                except Exception as exc:  # pragma: no cover
                    print(f"[Scheduler] Briefing generation failed: {exc}")
                await asyncio.sleep(3600)
            await asyncio.sleep(60)

