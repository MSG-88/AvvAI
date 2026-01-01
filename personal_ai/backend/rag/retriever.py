from __future__ import annotations

from typing import List

from personal_ai.backend.vectorstore.faiss_store import FaissVectorStore
from personal_ai.backend.rag.embeddings import embed_query
from personal_ai.backend.config.settings import get_settings, Settings


class Retriever:
    """Fetch top-K similar chunks using FAISS + LM Studio embeddings."""

    def __init__(self, vector_store: FaissVectorStore | None = None, settings: Settings | None = None):
        self.vector_store = vector_store or FaissVectorStore(settings=settings)
        self.settings = settings or get_settings()

    async def search(self, query: str) -> List[dict]:
        query_embedding = await embed_query(query, settings=self.settings)
        matches = self.vector_store.similarity_search(query_embedding, top_k=self.settings.top_k)
        results: List[dict] = []
        for meta, score in matches:
            meta_with_score = dict(meta)
            meta_with_score["score"] = score
            results.append(meta_with_score)
        return results

