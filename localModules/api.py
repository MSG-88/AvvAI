import os
from contextlib import asynccontextmanager
from typing import Any, Dict, List, Optional, Union

import httpx
from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, ConfigDict, Field

from llm_client import DEFAULT_BASE_URL, LLMClient


BASE_URL = os.getenv("LLM_BASE_URL", DEFAULT_BASE_URL)
client = LLMClient(base_url=BASE_URL)


@asynccontextmanager
async def lifespan(app: FastAPI):
    await client.start()
    try:
        yield
    finally:
        await client.aclose()


app = FastAPI(
    title="Local LLM Proxy",
    version="0.1.0",
    description="Proxies requests to the local LLM server at /v1/* endpoints.",
    lifespan=lifespan,
)

# Permissive CORS defaults for browser access; tighten origins if needed.
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


class ResponsePayload(BaseModel):
    model_config = ConfigDict(extra="allow")
    model: str = Field(..., description="Model identifier for /v1/responses")
    input: Any = Field(..., description="Input payload expected by the server")


class ChatMessage(BaseModel):
    model_config = ConfigDict(extra="allow")
    role: str
    content: Any


class ChatCompletionPayload(BaseModel):
    model_config = ConfigDict(extra="allow")
    model: str
    messages: List[ChatMessage]
    temperature: Optional[float] = None
    max_tokens: Optional[int] = None
    stream: Optional[bool] = False
    top_p: Optional[float] = None
    stop: Optional[Union[str, List[str]]] = None


class CompletionPayload(BaseModel):
    model_config = ConfigDict(extra="allow")
    model: str
    prompt: Union[str, List[str]]
    max_tokens: Optional[int] = None
    temperature: Optional[float] = None
    stream: Optional[bool] = False


class EmbeddingPayload(BaseModel):
    model_config = ConfigDict(extra="allow")
    model: str
    input: Union[str, List[str], List[int], List[List[int]]]


def _convert_error(exc: httpx.HTTPStatusError) -> HTTPException:
    detail = {"status_code": exc.response.status_code, "message": exc.response.text}
    return HTTPException(status_code=exc.response.status_code, detail=detail)


def _convert_request_error(exc: httpx.RequestError) -> HTTPException:
    return HTTPException(status_code=502, detail={"message": str(exc)})


@app.get("/")
async def root() -> Dict[str, str]:
    return {"message": "LLM proxy is running", "target": BASE_URL}


@app.get("/v1/models")
async def get_models() -> Dict[str, Any]:
    try:
        return await client.list_models()
    except httpx.HTTPStatusError as exc:
        raise _convert_error(exc)
    except httpx.RequestError as exc:
        raise _convert_request_error(exc)


@app.post("/v1/responses")
async def create_response(payload: ResponsePayload) -> Dict[str, Any]:
    try:
        return await client.create_response(payload.model_dump())
    except httpx.HTTPStatusError as exc:
        raise _convert_error(exc)
    except httpx.RequestError as exc:
        raise _convert_request_error(exc)


@app.post("/v1/chat/completions")
async def chat_completions(payload: ChatCompletionPayload) -> Dict[str, Any]:
    try:
        body = payload.model_dump(exclude_none=True)
        return await client.chat_completions(**body)
    except httpx.HTTPStatusError as exc:
        raise _convert_error(exc)
    except httpx.RequestError as exc:
        raise _convert_request_error(exc)


@app.post("/v1/completions")
async def completions(payload: CompletionPayload) -> Dict[str, Any]:
    try:
        body = payload.model_dump(exclude_none=True)
        return await client.completions(**body)
    except httpx.HTTPStatusError as exc:
        raise _convert_error(exc)
    except httpx.RequestError as exc:
        raise _convert_request_error(exc)


@app.post("/v1/embeddings")
async def embeddings(payload: EmbeddingPayload) -> Dict[str, Any]:
    try:
        body = payload.model_dump(exclude_none=True)
        return await client.embeddings(**body)
    except httpx.HTTPStatusError as exc:
        raise _convert_error(exc)
    except httpx.RequestError as exc:
        raise _convert_request_error(exc)
