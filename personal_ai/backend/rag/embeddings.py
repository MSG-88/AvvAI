from __future__ import annotations

from typing import List, Sequence

from personal_ai.backend.config.settings import get_settings, Settings
from personal_ai.backend.llm.client import get_lm_client, LMStudioClient


async def embed_documents(
    documents: Sequence[str], settings: Settings | None = None, client: LMStudioClient | None = None
) -> List[List[float]]:
    cfg = settings or get_settings()
    lm_client = client or await get_lm_client()
    embeddings = await lm_client.embed_texts(documents)
    return embeddings


async def embed_query(query: str, settings: Settings | None = None, client: LMStudioClient | None = None) -> List[float]:
    emb = await embed_documents([query], settings=settings, client=client)
    return emb[0]

