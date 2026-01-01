from __future__ import annotations

import asyncio
from typing import Any, Dict, Iterable, List, Sequence

import httpx

from personal_ai.backend.config.settings import get_settings, Settings


class LMStudioClient:
    """Async wrapper around LM Studio's OpenAI-compatible API."""

    def __init__(self, settings: Settings | None = None):
        self.settings = settings or get_settings()
        self._client: httpx.AsyncClient | None = None

    async def __aenter__(self) -> "LMStudioClient":
        await self.start()
        return self

    async def __aexit__(self, exc_type, exc, tb) -> None:
        await self.aclose()

    async def start(self) -> None:
        if self._client is None:
            headers = {"Authorization": f"Bearer {self.settings.lm_studio_api_key}"}
            self._client = httpx.AsyncClient(
                base_url=self.settings.lm_studio_base_url.rstrip("/"),
                headers=headers,
                timeout=60.0,
            )

    async def aclose(self) -> None:
        if self._client:
            await self._client.aclose()
            self._client = None

    async def _client_or_raise(self) -> httpx.AsyncClient:
        if self._client is None:
            await self.start()
        assert self._client is not None
        return self._client

    async def chat(
        self,
        messages: List[Dict[str, str]],
        temperature: float = 0.7,
        max_tokens: int | None = None,
    ) -> Dict[str, Any]:
        client = await self._client_or_raise()
        payload = {
            "model": self.settings.chat_model,
            "messages": messages,
            "temperature": temperature,
        }
        if max_tokens:
            payload["max_tokens"] = max_tokens
        response = await client.post("/chat/completions", json=payload)
        response.raise_for_status()
        return response.json()

    async def embed_texts(self, texts: Sequence[str]) -> List[List[float]]:
        client = await self._client_or_raise()
        payload = {"model": self.settings.embedding_model, "input": list(texts)}
        response = await client.post("/embeddings", json=payload)
        response.raise_for_status()
        data = response.json()
        embeddings = [item["embedding"] for item in data.get("data", [])]
        return embeddings

    async def models(self) -> Dict[str, Any]:
        client = await self._client_or_raise()
        response = await client.get("/models")
        response.raise_for_status()
        return response.json()


# Convenience singleton
_client_singleton: LMStudioClient | None = None
_client_lock = asyncio.Lock()


async def get_lm_client() -> LMStudioClient:
    global _client_singleton
    async with _client_lock:
        if _client_singleton is None:
            _client_singleton = LMStudioClient()
            await _client_singleton.start()
    return _client_singleton

