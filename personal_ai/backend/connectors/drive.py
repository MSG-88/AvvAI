from __future__ import annotations

import asyncio
import io
import json
from pathlib import Path
from typing import Any, Dict, List

from googleapiclient.discovery import build
from googleapiclient.errors import HttpError
from googleapiclient.http import MediaIoBaseDownload

from personal_ai.backend.config.settings import get_settings, Settings
from personal_ai.backend.connectors.auth import get_credentials
from personal_ai.backend.memory.long_term import LongTermMemory
from personal_ai.backend.rag.ingest import ingest_paths

DRIVE_SCOPES = ["https://www.googleapis.com/auth/drive.readonly"]


class DriveConnector:
    """Synchronises Google Drive documents and ingests them into RAG."""

    def __init__(self, memory: LongTermMemory, settings: Settings | None = None):
        self.settings = settings or get_settings()
        self.memory = memory

    async def sync(self, page_size: int = 40) -> Dict[str, Any]:
        creds = await asyncio.to_thread(
            get_credentials, DRIVE_SCOPES, self.settings.drive_token_path, self.settings
        )
        service = build("drive", "v3", credentials=creds, cache_discovery=False)
        try:
            results = (
                service.files()
                .list(
                    pageSize=page_size,
                    fields="files(id, name, mimeType, modifiedTime)",
                    q="trashed=false",
                )
                .execute()
            )
        except HttpError as exc:
            return {"status": "error", "detail": str(exc)}

        files = results.get("files", [])
        downloaded_paths: List[Path] = []
        for file in files:
            file_id = file["id"]
            name = file["name"]
            modified = file.get("modifiedTime", "")
            dest = self.settings.drive_cache_dir / f"{file_id}_{name}"
            meta_path = dest.with_suffix(dest.suffix + ".meta.json")
            # Skip unchanged files
            if meta_path.exists():
                try:
                    current_meta = json.loads(meta_path.read_text())
                    if current_meta.get("modifiedTime") == modified:
                        continue
                except Exception:
                    pass
            dest.parent.mkdir(parents=True, exist_ok=True)
            request = service.files().get_media(fileId=file_id)
            fh = io.BytesIO()
            downloader = MediaIoBaseDownload(fh, request)
            done = False
            while not done:
                _, done = downloader.next_chunk()
            dest.write_bytes(fh.getvalue())
            meta_path.write_text(json.dumps(file, indent=2), encoding="utf-8")
            downloaded_paths.append(dest)

        if downloaded_paths:
            await ingest_paths(downloaded_paths, vector_store=self.memory.semantic, settings=self.settings)

        return {"status": "ok", "processed": len(downloaded_paths)}

