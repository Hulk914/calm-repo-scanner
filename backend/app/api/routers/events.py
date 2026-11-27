"""One socket multiplexes committed scan events; heartbeat and REST repair missed delivery."""

import json
import time

from fastapi import APIRouter, WebSocket, WebSocketDisconnect
from redis.asyncio import Redis

from app.core.config import get_settings

router = APIRouter(tags=["events"])


@router.websocket("/scans/events")
async def scan_events(websocket: WebSocket):
    settings = get_settings()
    origin = websocket.headers.get("origin")
    if origin is not None and origin not in settings.frontend_origins:
        await websocket.close(code=1008)
        return
    await websocket.accept()
    client = Redis.from_url(settings.redis_url.get_secret_value(), socket_connect_timeout=2, socket_timeout=3)
    try:
        async with client.pubsub() as pubsub:
            await pubsub.subscribe("archlens:scan-events")
            await websocket.send_json({"type": "connected"})
            heartbeat = time.monotonic()
            while True:
                message = await pubsub.get_message(ignore_subscribe_messages=True, timeout=1)
                if message and message.get("type") == "message":
                    scan = json.loads(message["data"])
                    if scan.get("source_kind") != "OPERATIONAL":
                        await websocket.send_json({"type": "scan", "scan": scan})
                if time.monotonic() - heartbeat >= 15:
                    await websocket.send_json({"type": "heartbeat"})
                    heartbeat = time.monotonic()
    except WebSocketDisconnect:
        pass
    except Exception:
        try:
            await websocket.close(code=1013)
        except Exception:
            pass
    finally:
        await client.aclose()
