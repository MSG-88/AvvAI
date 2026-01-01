from __future__ import annotations

import asyncio
import json
from pathlib import Path
from typing import Any, Dict

from fastapi import Body, Depends, FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware

from personal_ai.backend.agents.executor import AgentExecutor
from personal_ai.backend.agents.scheduler import Scheduler
from personal_ai.backend.config.settings import get_settings, Settings
from personal_ai.backend.connectors.drive import DriveConnector
from personal_ai.backend.connectors.gmail import GmailConnector
from personal_ai.backend.memory.long_term import LongTermMemory
from personal_ai.backend.security.api_key import verify_api_key
from personal_ai.backend.vectorstore.faiss_store import FaissVectorStore
from personal_ai.backend.vectorstore.memory_store import MemoryStore


app = FastAPI(title="Personal AI (LM Studio)", version="0.1.0")
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


def init_runtime(app: FastAPI) -> None:
    settings = get_settings()
    semantic = FaissVectorStore(settings=settings)
    structured = MemoryStore(settings=settings)
    memory = LongTermMemory(semantic, structured, settings=settings)
    executor = AgentExecutor(memory=memory, settings=settings)
    gmail = GmailConnector(memory, settings=settings)
    drive = DriveConnector(memory, settings=settings)
    scheduler = Scheduler(gmail=gmail, drive=drive, agent=executor, settings=settings)
    app.state.settings = settings
    app.state.memory = memory
    app.state.executor = executor
    app.state.gmail = gmail
    app.state.drive = drive
    app.state.scheduler = scheduler


@app.on_event("startup")
async def startup_event() -> None:
    init_runtime(app)
    await app.state.scheduler.start()


@app.on_event("shutdown")
async def shutdown_event() -> None:
    await app.state.scheduler.stop()


@app.post("/chat")
async def chat(
    payload: Dict[str, Any] = Body(...),
    _: str = Depends(verify_api_key),
):
    message = payload.get("message")
    if not message:
        raise HTTPException(status_code=400, detail="message is required")
    result = await app.state.executor.handle_chat(message)
    # handle sync triggers inline for convenience
    if result.get("status") == "trigger_gmail_sync":
        result["sync"] = await app.state.gmail.sync()
    if result.get("status") == "trigger_drive_sync":
        result["sync"] = await app.state.drive.sync()
    return result


@app.get("/briefing")
async def get_briefing(_: str = Depends(verify_api_key)):
    path: Path = app.state.settings.briefing_path
    if path.exists():
        data = json.loads(path.read_text(encoding="utf-8"))
        return data
    generated = await app.state.executor.generate_briefing()
    return generated


@app.get("/reminders")
async def list_reminders(_: str = Depends(verify_api_key)):
    reminders = app.state.memory.structured.upcoming(days=90)
    return {"reminders": [r.__dict__ for r in reminders]}


@app.post("/sync/gmail")
async def sync_gmail(_: str = Depends(verify_api_key)):
    result = await app.state.gmail.sync()
    return result


@app.post("/sync/drive")
async def sync_drive(_: str = Depends(verify_api_key)):
    result = await app.state.drive.sync()
    return result

