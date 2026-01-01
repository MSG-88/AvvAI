from __future__ import annotations

import functools
import os
from pathlib import Path
from typing import Optional

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Centralised, typed configuration."""

    # LM Studio / LLM
    lm_studio_base_url: str = Field(
        default="http://127.0.0.1:1234/v1", description="LM Studio OpenAI-compatible endpoint"
    )
    lm_studio_api_key: str = Field(default="lm-studio", description="API key for LM Studio")
    chat_model: str = Field(default="lmstudio-chat", description="Model name for chat completions")
    embedding_model: str = Field(default="lmstudio-embed", description="Model name for embeddings")

    # API security
    api_key: str = Field(default="change-me", description="API key required on all endpoints")

    # Paths
    base_dir: Path = Field(default_factory=lambda: Path(__file__).resolve().parents[2])
    data_dir: Path = Field(default_factory=lambda: Path("personal_ai/data"))
    vector_db_path: Path = Field(default_factory=lambda: Path("personal_ai/data/vector_db/index.faiss"))
    vector_db_meta_path: Path = Field(default_factory=lambda: Path("personal_ai/data/vector_db/meta.pkl"))
    structured_memory_path: Path = Field(
        default_factory=lambda: Path("personal_ai/data/vector_db/memory.sqlite")
    )
    briefing_path: Path = Field(default_factory=lambda: Path("personal_ai/data/vector_db/briefing.json"))
    gmail_cache_dir: Path = Field(default_factory=lambda: Path("personal_ai/data/gmail_cache"))
    drive_cache_dir: Path = Field(default_factory=lambda: Path("personal_ai/data/drive_cache"))
    raw_data_dir: Path = Field(default_factory=lambda: Path("personal_ai/data/raw"))

    # Google OAuth
    google_client_secrets_path: Path = Field(default_factory=lambda: Path("google_client_secret.json"))
    gmail_token_path: Path = Field(default_factory=lambda: Path("personal_ai/data/gmail_token.bin"))
    drive_token_path: Path = Field(default_factory=lambda: Path("personal_ai/data/drive_token.bin"))
    token_encryption_key: Optional[str] = Field(
        default=None, description="Fernet key for encrypting OAuth tokens at rest"
    )

    # Scheduling
    gmail_poll_minutes: int = 30
    drive_sync_minutes: int = 60
    briefing_hour_utc: int = 5
    briefing_minute_utc: int = 30

    # RAG and chunking
    chunk_size: int = 1200
    chunk_overlap: int = 120
    top_k: int = 6

    # Networking
    public_base_url: Optional[str] = Field(
        default=None, description="Optional public URL when LM Studio exposes a remote endpoint"
    )

    model_config = SettingsConfigDict(env_file=".env", env_prefix="PAI_", extra="ignore")

    def ensure_directories(self) -> None:
        """Create necessary directories if they don't already exist."""
        for path in [
            self.data_dir,
            self.gmail_cache_dir,
            self.drive_cache_dir,
            self.raw_data_dir,
            self.vector_db_path.parent,
            self.briefing_path.parent,
        ]:
            Path(path).mkdir(parents=True, exist_ok=True)


@functools.lru_cache(maxsize=1)
def get_settings() -> Settings:
    settings = Settings()
    # Normalize all paths relative to base_dir
    settings.data_dir = Path(settings.data_dir).resolve()
    settings.vector_db_path = Path(settings.vector_db_path).resolve()
    settings.vector_db_meta_path = Path(settings.vector_db_meta_path).resolve()
    settings.structured_memory_path = Path(settings.structured_memory_path).resolve()
    settings.briefing_path = Path(settings.briefing_path).resolve()
    settings.gmail_cache_dir = Path(settings.gmail_cache_dir).resolve()
    settings.drive_cache_dir = Path(settings.drive_cache_dir).resolve()
    settings.raw_data_dir = Path(settings.raw_data_dir).resolve()
    settings.google_client_secrets_path = Path(settings.google_client_secrets_path).resolve()
    settings.gmail_token_path = Path(settings.gmail_token_path).resolve()
    settings.drive_token_path = Path(settings.drive_token_path).resolve()
    settings.ensure_directories()
    # Warn in logs (print) if default API key is used
    if settings.api_key == "change-me":
        print("WARNING: Using default API key. Set PAI_API_KEY for security.")
    # Allow overriding LM Studio URL when remote tunneling is used
    if settings.public_base_url:
        os.environ["LM_STUDIO_BASE_URL"] = settings.public_base_url
    return settings

