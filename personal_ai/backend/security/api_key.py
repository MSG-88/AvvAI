from __future__ import annotations

from fastapi import Depends, HTTPException, Security, status
from fastapi.security import APIKeyHeader

from personal_ai.backend.config.settings import get_settings, Settings


api_key_header = APIKeyHeader(name="x-api-key", auto_error=False)


def verify_api_key(
    supplied_key: str | None = Security(api_key_header),
    settings: Settings = Depends(get_settings),
) -> str:
    """FastAPI dependency to enforce API-key access."""
    if supplied_key is None or supplied_key != settings.api_key:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid or missing API key",
        )
    return supplied_key

