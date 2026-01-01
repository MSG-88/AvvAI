from __future__ import annotations

import json
from datetime import datetime
from pathlib import Path
from typing import Dict, List

from personal_ai.backend.agents.planner import Planner
from personal_ai.backend.config.settings import get_settings, Settings
from personal_ai.backend.llm.client import get_lm_client, LMStudioClient
from personal_ai.backend.llm.prompts import load_prompt
from personal_ai.backend.memory.long_term import LongTermMemory
from personal_ai.backend.rag.retriever import Retriever


class AgentExecutor:
    """Routes user intents through planner, retriever, memory, and the LLM."""

    def __init__(
        self,
        memory: LongTermMemory,
        retriever: Retriever | None = None,
        planner: Planner | None = None,
        settings: Settings | None = None,
    ):
        self.settings = settings or get_settings()
        self.memory = memory
        self.retriever = retriever or Retriever(vector_store=self.memory.semantic, settings=self.settings)
        self.planner = planner or Planner()

    async def handle_chat(self, message: str) -> Dict[str, object]:
        plan = self.planner.decide(message)
        if plan.action == "briefing":
            return await self.generate_briefing()
        if plan.action == "reminders":
            reminders = self.memory.structured.upcoming(days=60)
            return {"reminders": [r.__dict__ for r in reminders]}
        if plan.action == "sync_gmail":
            return {"status": "trigger_gmail_sync"}
        if plan.action == "sync_drive":
            return {"status": "trigger_drive_sync"}
        if plan.action == "memory_query":
            facts = await self.memory.search_facts(message)
            return {"memories": facts}
        return await self.chat_with_rag(message)

    async def chat_with_rag(self, message: str) -> Dict[str, object]:
        lm_client = await get_lm_client()
        system_prompt = load_prompt("system.txt")
        rag_prompt = load_prompt("rag.txt")
        context_matches = await self.retriever.search(message)
        context_text = "\n---\n".join(
            [json.dumps({"source": m.get("source"), "content": m}, ensure_ascii=False) for m in context_matches]
        )
        user_prompt = rag_prompt.format(context=context_text or "No retrieved context.", question=message)
        response = await lm_client.chat(
            [
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": user_prompt},
            ]
        )
        reply = response["choices"][0]["message"]["content"]
        return {"reply": reply, "context": context_matches}

    async def generate_briefing(self) -> Dict[str, object]:
        system_prompt = load_prompt("system.txt")
        briefing_prompt = load_prompt("briefing.txt")
        upcoming = self.memory.structured.upcoming(days=90)
        recent_finance = self.memory.structured.get_events(category="FINANCE", limit=20)
        context_lines: List[str] = []
        for ev in upcoming:
            context_lines.append(f"DEADLINE: {ev.description} on {ev.date} ({ev.category})")
        for ev in recent_finance:
            context_lines.append(f"FINANCE: {ev.description} ({ev.metadata})")
        context = "\n".join(context_lines) if context_lines else "No recent events."
        lm_client = await get_lm_client()
        response = await lm_client.chat(
            [
                {"role": "system", "content": system_prompt},
                {
                    "role": "user",
                    "content": briefing_prompt + "\n\nContext:\n" + context,
                },
            ]
        )
        briefing_text = response["choices"][0]["message"]["content"]
        # persist
        self.settings.briefing_path.parent.mkdir(parents=True, exist_ok=True)
        self.settings.briefing_path.write_text(
            json.dumps({"generated_at": datetime.utcnow().isoformat(), "text": briefing_text}, indent=2),
            encoding="utf-8",
        )
        return {"briefing": briefing_text}

