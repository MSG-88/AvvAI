from __future__ import annotations

from typing import List, Optional

from personal_ai.backend.vectorstore.faiss_store import FaissVectorStore
from personal_ai.backend.vectorstore.memory_store import MemoryStore, MemoryEvent
from personal_ai.backend.rag.embeddings import embed_documents, embed_query
from personal_ai.backend.config.settings import get_settings, Settings


class LongTermMemory:
    """Two-tier memory: semantic (FAISS) + structured events (SQLite)."""

    def __init__(
        self,
        vector_store: FaissVectorStore | None = None,
        structured_store: MemoryStore | None = None,
        settings: Settings | None = None,
    ):
        self.settings = settings or get_settings()
        self.semantic = vector_store or FaissVectorStore(settings=self.settings)
        self.structured = structured_store or MemoryStore(settings=self.settings)

    async def add_facts(self, texts: List[str], metadata: Optional[List[dict]] = None) -> None:
        metadata = metadata or [{} for _ in texts]
        embeddings = await embed_documents(texts, settings=self.settings)
        self.semantic.add_texts(embeddings, metadata)

    async def search_facts(self, query: str) -> List[dict]:
        query_embedding = await embed_query(query, settings=self.settings)
        matches = self.semantic.similarity_search(query_embedding, top_k=self.settings.top_k)
        results: List[dict] = []
        for meta, score in matches:
            meta_with_score = dict(meta)
            meta_with_score["score"] = score
            results.append(meta_with_score)
        return results

    def add_event(self, event: MemoryEvent) -> None:
        self.structured.add_event(event)

    def upcoming_events(self, days: int = 30):
        return self.structured.upcoming(days=days)

    def events(self, category: Optional[str] = None, limit: int = 50):
        return self.structured.get_events(category=category, limit=limit)

