from __future__ import annotations

import json
import mimetypes
from pathlib import Path
from typing import Iterable, List, Tuple

import pandas as pd
from pypdf import PdfReader

try:
    import docx  # type: ignore
except ImportError:  # pragma: no cover - optional dependency
    docx = None

from personal_ai.backend.rag.chunking import chunk_text
from personal_ai.backend.rag.embeddings import embed_documents
from personal_ai.backend.vectorstore.faiss_store import FaissVectorStore
from personal_ai.backend.config.settings import get_settings, Settings


def _read_text_file(path: Path) -> str:
    return path.read_text(encoding="utf-8", errors="ignore")


def _read_pdf(path: Path) -> str:
    reader = PdfReader(path)
    texts = []
    for page in reader.pages:
        texts.append(page.extract_text() or "")
    return "\n".join(texts)


def _read_docx(path: Path) -> str:
    if docx is None:
        raise RuntimeError("python-docx is required to read DOCX files.")
    document = docx.Document(path)
    return "\n".join([p.text for p in document.paragraphs])


def _read_spreadsheet(path: Path) -> str:
    df = pd.read_excel(path) if path.suffix.lower() in [".xls", ".xlsx"] else pd.read_csv(path)
    return df.to_csv(index=False)


def load_text_from_file(path: Path) -> str:
    mime, _ = mimetypes.guess_type(path.name)
    suffix = path.suffix.lower()
    if suffix in [".txt", ".md", ".markdown"]:
        return _read_text_file(path)
    if suffix in [".pdf"]:
        return _read_pdf(path)
    if suffix in [".docx", ".doc"]:
        return _read_docx(path)
    if suffix in [".csv", ".xls", ".xlsx"]:
        return _read_spreadsheet(path)
    # Fallback
    return _read_text_file(path)


async def ingest_paths(
    paths: Iterable[Path],
    vector_store: FaissVectorStore | None = None,
    settings: Settings | None = None,
) -> List[dict]:
    cfg = settings or get_settings()
    store = vector_store or FaissVectorStore(settings=cfg)
    metadatas: List[dict] = []
    texts: List[str] = []

    for path in paths:
        text = load_text_from_file(path)
        for idx, chunk in enumerate(chunk_text(text, settings=cfg)):
            texts.append(chunk)
            metadatas.append(
                {
                    "source": str(path),
                    "chunk_id": idx,
                    "path": str(path),
                }
            )

    if not texts:
        return []

    embeddings = await embed_documents(texts, settings=cfg)
    store.add_texts(embeddings, metadatas)
    return metadatas

