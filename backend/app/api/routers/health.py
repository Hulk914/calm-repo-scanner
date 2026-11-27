"""Dependency probes are bounded and never call Gemini or LangSmith."""

import asyncio
import sqlite3
from pathlib import Path

import httpx
from fastapi import APIRouter
from fastapi.responses import JSONResponse
from redis.asyncio import Redis
from sqlalchemy.engine import make_url

from app.core.config import get_settings

router = APIRouter(prefix="/health", tags=["health"])


@router.get("/live")
async def live() -> dict:
    return {"status": "ok", "application": "ArchLens"}


@router.get("")
async def health() -> JSONResponse:
    settings = get_settings()

    async def queue_probe() -> str:
        try:
            async with Redis.from_url(settings.redis_url.get_secret_value(), socket_connect_timeout=1,
                                      socket_timeout=1) as client:
                await client.ping()
            return "AVAILABLE"
        except Exception:
            return "UNAVAILABLE"

    async def chroma_probe() -> str:
        try:
            async with httpx.AsyncClient(timeout=1.5, trust_env=False) as client:
                response = await client.get(f"http://{settings.chroma_host}:{settings.chroma_port}/api/v2/heartbeat")
                response.raise_for_status()
            return "AVAILABLE"
        except Exception:
            return "UNAVAILABLE"

    def storage_probe() -> str:
        try:
            with sqlite3.connect(str(Path(make_url(settings.database_url).database)), timeout=1) as database:
                database.execute("SELECT 1")
            return "AVAILABLE"
        except sqlite3.Error:
            return "UNAVAILABLE"

    queue, chroma, storage = await asyncio.gather(queue_probe(), chroma_probe(), asyncio.to_thread(storage_probe))
    ready = queue == storage == "AVAILABLE"
    return JSONResponse(status_code=200 if ready else 503, content={
        "status": "READY" if ready else "DEGRADED", "application": settings.app_name,
        "services": {"api": "AVAILABLE", "storage": storage, "queue": queue, "chroma": chroma},
        "features": {"gemini": settings.ai_status, "langsmith": settings.tracing_status},
        "poll_interval_seconds": settings.poll_interval_seconds,
    })
