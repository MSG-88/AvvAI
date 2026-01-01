from __future__ import annotations

import json
from pathlib import Path
from typing import Iterable, Optional

from cryptography.fernet import Fernet
from google.auth.transport.requests import Request
from google.oauth2.credentials import Credentials
from google_auth_oauthlib.flow import InstalledAppFlow

from personal_ai.backend.config.settings import get_settings, Settings


def _ensure_cipher(settings: Settings) -> Optional[Fernet]:
    """Return a Fernet cipher, generating and persisting one if missing."""
    key = settings.token_encryption_key
    key_path = settings.data_dir / "fernet.key"
    if not key and key_path.exists():
        key = key_path.read_text().strip()
    elif not key:
        key = Fernet.generate_key().decode()
        key_path.write_text(key)
        print(f"Generated token encryption key at {key_path}. Keep this file safe.")
    settings.token_encryption_key = key
    try:
        return Fernet(key.encode())
    except Exception:
        return None


def _load_credentials_from_token(path: Path, settings: Settings) -> Optional[Credentials]:
    if not path.exists():
        return None
    cipher = _ensure_cipher(settings)
    raw = path.read_bytes()
    try:
        decrypted = cipher.decrypt(raw) if cipher else raw
    except Exception:
        decrypted = raw
    data = json.loads(decrypted.decode())
    return Credentials.from_authorized_user_info(data)


def _persist_credentials(creds: Credentials, path: Path, settings: Settings) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    data = json.dumps(json.loads(creds.to_json()))
    cipher = _ensure_cipher(settings)
    payload = cipher.encrypt(data.encode()) if cipher else data.encode()
    path.write_bytes(payload)


def get_credentials(scopes: Iterable[str], token_path: Path, settings: Settings | None = None) -> Credentials:
    cfg = settings or get_settings()
    creds = _load_credentials_from_token(token_path, cfg)
    if creds and creds.expired and creds.refresh_token:
        creds.refresh(Request())
        _persist_credentials(creds, token_path, cfg)

    if not creds:
        flow = InstalledAppFlow.from_client_secrets_file(
            str(cfg.google_client_secrets_path),
            scopes=scopes,
        )
        creds = flow.run_local_server(port=0, prompt="consent")
        _persist_credentials(creds, token_path, cfg)
    return creds

