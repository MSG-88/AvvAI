from __future__ import annotations

from pathlib import Path


def load_prompt(name: str) -> str:
    base = Path(__file__).resolve().parent
    path = base / name
    return path.read_text(encoding="utf-8")

