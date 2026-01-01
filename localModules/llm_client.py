"""
Async client for the local LLM server.

Usage:

    import asyncio
    from llm_client import LLMClient

    async def main():
        async with LLMClient() as client:
            models = await client.list_models()
            print(models)
            reply = await client.chat_completions(
                model="your-model-id",
                messages=[{"role": "user", "content": "Hello"}],
            )
            print(reply)

    asyncio.run(main())
"""

from __future__ import annotations

import os
from typing import Any, Dict, List, Optional, Union

import httpx


DEFAULT_BASE_URL = os.getenv("LLM_BASE_URL", "http://172.20.20.25:1234")


class LLMClient:
    """
    Lightweight async wrapper around the local LLM server HTTP API.

    The client keeps a single httpx.AsyncClient instance open. Use as an
    async context manager or call start/aclose manually.
    """

    def __init__(self, base_url: str = DEFAULT_BASE_URL, timeout: float = 30.0):
        self.base_url = base_url.rstrip("/")
        self.timeout = timeout
        self._client: Optional[httpx.AsyncClient] = None

    async def start(self) -> None:
        if self._client is None:
            self._client = httpx.AsyncClient(
                base_url=self.base_url,
                timeout=self.timeout,
                headers={"Accept": "application/json"},
            )

    async def aclose(self) -> None:
        if self._client is not None:
            await self._client.aclose()
            self._client = None

    async def __aenter__(self) -> "LLMClient":
        await self.start()
        return self

    async def __aexit__(self, exc_type, exc, tb) -> None:
        await self.aclose()

    async def _get_client(self) -> httpx.AsyncClient:
        if self._client is None:
            await self.start()
        assert self._client is not None
        return self._client

    async def list_models(self) -> Dict[str, Any]:
        client = await self._get_client()
        response = await client.get("/v1/models")
        response.raise_for_status()
        return response.json()

    async def create_response(self, payload: Dict[str, Any]) -> Dict[str, Any]:
        client = await self._get_client()
        response = await client.post("/v1/responses", json=payload)
        response.raise_for_status()
        return response.json()

    async def chat_completions(
        self,
        *,
        model: str,
        messages: List[Dict[str, Any]],
        **kwargs: Any,
    ) -> Dict[str, Any]:
        data: Dict[str, Any] = {"model": model, "messages": messages}
        data.update(kwargs)
        client = await self._get_client()
        response = await client.post("/v1/chat/completions", json=data)
        response.raise_for_status()
        return response.json()

    async def completions(
        self,
        *,
        model: str,
        prompt: Union[str, List[str]],
        **kwargs: Any,
    ) -> Dict[str, Any]:
        data: Dict[str, Any] = {"model": model, "prompt": prompt}
        data.update(kwargs)
        client = await self._get_client()
        response = await client.post("/v1/completions", json=data)
        response.raise_for_status()
        return response.json()

    async def embeddings(
        self,
        *,
        model: str,
        inputs: Union[str, List[str]],
        **kwargs: Any,
    ) -> Dict[str, Any]:
        data: Dict[str, Any] = {"model": model, "input": inputs}
        data.update(kwargs)
        client = await self._get_client()
        response = await client.post("/v1/embeddings", json=data)
        response.raise_for_status()
        return response.json()
