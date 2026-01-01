from __future__ import annotations

import json
import pickle
from pathlib import Path
from typing import Iterable, List, Tuple

import numpy as np

try:
    import faiss  # type: ignore
except Exception as exc:  # pragma: no cover - import guard
    raise RuntimeError(
        "faiss is required. Install faiss-cpu on Windows: pip install faiss-cpu"
    ) from exc

from personal_ai.backend.config.settings import get_settings, Settings


def _normalize(vectors: np.ndarray) -> np.ndarray:
    norms = np.linalg.norm(vectors, axis=1, keepdims=True)
    norms[norms == 0] = 1e-6
    return vectors / norms


class FaissVectorStore:
    """Simple FAISS wrapper storing embeddings + metadata on disk."""

    def __init__(self, settings: Settings | None = None):
        self.settings = settings or get_settings()
        self.index_path = Path(self.settings.vector_db_path)
        self.meta_path = Path(self.settings.vector_db_meta_path)
        self.index: faiss.Index | None = None
        self.metadata: List[dict] = []
        self._load_or_init()

    def _load_or_init(self) -> None:
        if self.index_path.exists() and self.meta_path.exists():
            self.index = faiss.read_index(str(self.index_path))
            with open(self.meta_path, "rb") as f:
                self.metadata = pickle.load(f)
        else:
            self.index = None
            self.metadata = []

    def _persist(self) -> None:
        if self.index is None:
            return
        self.index_path.parent.mkdir(parents=True, exist_ok=True)
        faiss.write_index(self.index, str(self.index_path))
        with open(self.meta_path, "wb") as f:
            pickle.dump(self.metadata, f)

    def add_texts(self, embeddings: List[List[float]], metadatas: List[dict]) -> None:
        if len(embeddings) == 0:
            return
        vectors = np.array(embeddings, dtype="float32")
        vectors = _normalize(vectors)
        dim = vectors.shape[1]

        if self.index is None:
            self.index = faiss.IndexFlatIP(dim)

        self.index.add(vectors)
        self.metadata.extend(metadatas)
        self._persist()

    def similarity_search(self, query_embedding: List[float], top_k: int = 5) -> List[Tuple[dict, float]]:
        if self.index is None or self.index.ntotal == 0:
            return []
        query = np.array([query_embedding], dtype="float32")
        query = _normalize(query)
        scores, idxs = self.index.search(query, top_k)
        results: List[Tuple[dict, float]] = []
        for score, idx in zip(scores[0], idxs[0]):
            if idx == -1:
                continue
            meta = self.metadata[idx]
            results.append((meta, float(score)))
        return results

