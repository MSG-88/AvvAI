from __future__ import annotations

from typing import List

from personal_ai.backend.config.settings import get_settings, Settings


def chunk_text(text: str, settings: Settings | None = None) -> List[str]:
    """Simple length-based chunking with overlap."""
    cfg = settings or get_settings()
    size = cfg.chunk_size
    overlap = cfg.chunk_overlap
    chunks: List[str] = []
    cursor = 0
    while cursor < len(text):
        end = cursor + size
        chunks.append(text[cursor:end])
        cursor = end - overlap
        if cursor < 0:
            cursor = 0
    return [c.strip() for c in chunks if c.strip()]

