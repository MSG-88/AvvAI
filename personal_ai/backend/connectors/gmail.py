from __future__ import annotations

import asyncio
import base64
import json
import re
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, List

from dateutil import parser as date_parser
from googleapiclient.discovery import build
from googleapiclient.errors import HttpError

from personal_ai.backend.config.settings import get_settings, Settings
from personal_ai.backend.connectors.auth import get_credentials
from personal_ai.backend.memory.long_term import LongTermMemory
from personal_ai.backend.rag.chunking import chunk_text
from personal_ai.backend.rag.embeddings import embed_documents
from personal_ai.backend.vectorstore.memory_store import MemoryEvent

GMAIL_SCOPES = ["https://www.googleapis.com/auth/gmail.readonly"]


def _decode_part(part: Dict[str, Any]) -> str:
    body = part.get("body", {})
    data = body.get("data")
    if not data:
        return ""
    decoded_bytes = base64.urlsafe_b64decode(data.encode("utf-8"))
    return decoded_bytes.decode(errors="ignore")


def _extract_payload(payload: Dict[str, Any]) -> str:
    mime_type = payload.get("mimeType", "")
    if mime_type == "text/plain":
        return _decode_part(payload)
    if mime_type == "text/html":
        html = _decode_part(payload)
        return re.sub("<[^<]+?>", "", html)
    parts = payload.get("parts", [])
    text_parts = []
    for part in parts:
        text_parts.append(_extract_payload(part))
    return "\n".join([p for p in text_parts if p])


class GmailConnector:
    """Polls Gmail, caches emails locally, and feeds them into memory + RAG."""

    def __init__(self, memory: LongTermMemory, settings: Settings | None = None):
        self.settings = settings or get_settings()
        self.memory = memory

    async def sync(self, max_messages: int = 25) -> Dict[str, Any]:
        creds = await asyncio.to_thread(
            get_credentials, GMAIL_SCOPES, self.settings.gmail_token_path, self.settings
        )
        service = build("gmail", "v1", credentials=creds, cache_discovery=False)
        try:
            result = service.users().messages().list(userId="me", maxResults=max_messages).execute()
            messages = result.get("messages", [])
        except HttpError as exc:
            return {"status": "error", "detail": str(exc)}

        processed = 0
        for msg in messages:
            msg_id = msg["id"]
            cache_path = self.settings.gmail_cache_dir / f"{msg_id}.json"
            if cache_path.exists():
                continue
            data = await asyncio.to_thread(
                lambda: service.users().messages().get(userId="me", id=msg_id, format="full").execute()
            )
            if not data:
                continue
            parsed = self._parse_message(data)
            if parsed["attachments"]:
                await asyncio.to_thread(self._download_attachments, service, parsed["id"], parsed["attachments"])
            self._persist_email(cache_path, parsed)
            await self._index_email(parsed)
            self._store_entities(parsed)
            processed += 1

        return {"status": "ok", "processed": processed}

    def _persist_email(self, path: Path, payload: dict) -> None:
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(payload, indent=2), encoding="utf-8")

    def _parse_message(self, message: dict) -> dict:
        payload = message.get("payload", {})
        headers = payload.get("headers", [])
        header_map = {h["name"].lower(): h["value"] for h in headers}

        body_text = _extract_payload(payload)

        parsed = {
            "id": message.get("id"),
            "snippet": message.get("snippet"),
            "from": header_map.get("from"),
            "to": header_map.get("to"),
            "subject": header_map.get("subject"),
            "date": header_map.get("date"),
            "body": body_text,
            "attachments": [],
        }

        for part in payload.get("parts", []):
            if part.get("filename"):
                attachment_id = part["body"].get("attachmentId")
                parsed["attachments"].append(
                    {
                        "filename": part["filename"],
                        "attachment_id": attachment_id,
                        "mimeType": part.get("mimeType"),
                    }
                )
        return parsed

    def _download_attachments(self, service, message_id: str, attachments: List[dict]) -> None:
        for attachment in attachments:
            att_id = attachment.get("attachment_id")
            filename = attachment.get("filename") or f"{att_id}.bin"
            if not att_id:
                continue
            data = (
                service.users()
                .messages()
                .attachments()
                .get(userId="me", messageId=message_id, id=att_id)
                .execute()
            )
            file_bytes = base64.urlsafe_b64decode(data.get("data", "").encode("utf-8"))
            path = self.settings.gmail_cache_dir / f"{message_id}_{filename}"
            path.write_bytes(file_bytes)

    async def _index_email(self, email_obj: dict) -> None:
        body = email_obj.get("body") or ""
        subject = email_obj.get("subject") or ""
        compound = f"Subject: {subject}\nFrom: {email_obj.get('from')}\n{body}"
        chunks = chunk_text(compound, settings=self.settings)
        if not chunks:
            return
        metadatas = []
        for idx, _ in enumerate(chunks):
            metadatas.append(
                {
                    "source": "gmail",
                    "email_id": email_obj.get("id"),
                    "chunk_id": idx,
                    "subject": subject,
                    "from": email_obj.get("from"),
                    "date": email_obj.get("date"),
                }
            )
        embeddings = await embed_documents(chunks, settings=self.settings)
        self.memory.semantic.add_texts(embeddings, metadatas)

    def _store_entities(self, email_obj: dict) -> None:
        entities = extract_entities_from_email(email_obj)
        for entity in entities:
            self.memory.add_event(entity)


def extract_entities_from_email(email_obj: dict) -> List[MemoryEvent]:
    body = email_obj.get("body") or ""
    subject = email_obj.get("subject") or ""
    text = f"{subject}\n{body}"
    entities: List[MemoryEvent] = []

    money_regex = r"((?:INR|USD|EUR|GBP|JPY|SGD|CAD|AUD|CHF|RS))\s?([\d,]+(?:\.\d{1,2})?)"
    for match in re.finditer(money_regex, text, flags=re.IGNORECASE):
        currency = match.group(1).upper()
        amount_str = match.group(2).replace(",", "")
        try:
            amount = float(amount_str)
            entities.append(
                MemoryEvent(
                    category="FINANCE",
                    description=f"Spend {currency} {amount_str} - {subject}",
                    date=datetime.utcnow().isoformat(),
                    confidence=0.8,
                    source="email",
                    metadata={"amount": amount, "currency": currency},
                )
            )
        except ValueError:
            continue

    patterns = [
        r"expires?\s+on\s+([A-Za-z0-9 ,/-]+)",
        r"renewal\s+date\s*[:\-]?\s*([A-Za-z0-9 ,/-]+)",
        r"due\s+on\s+([A-Za-z0-9 ,/-]+)",
        r"expiry\s*[:\-]?\s*([A-Za-z0-9 ,/-]+)",
    ]
    for pat in patterns:
        for match in re.finditer(pat, text, flags=re.IGNORECASE):
            raw_date = match.group(1)
            try:
                parsed_date = date_parser.parse(raw_date, fuzzy=True)
            except Exception:
                continue
            entities.append(
                MemoryEvent(
                    category="REMINDER",
                    description=f"{subject or 'Email reminder'} - {raw_date}",
                    date=parsed_date.isoformat(),
                    confidence=0.75,
                    source="email",
                    metadata={"email_id": email_obj.get("id")},
                )
            )

    if re.search(r"subscription|auto\-renew|plan", text, flags=re.IGNORECASE):
        entities.append(
            MemoryEvent(
                category="SUBSCRIPTION",
                description=f"Subscription mention: {subject}",
                date=datetime.utcnow().isoformat(),
                confidence=0.6,
                source="email",
                metadata={"email_id": email_obj.get("id")},
            )
        )
    return entities

