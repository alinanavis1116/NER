"""WebSocket hub: pushes vehicle, incident, alert and corridor updates to every dashboard."""
import asyncio
import json
import logging
from typing import Optional

from fastapi import WebSocket

log = logging.getLogger("ner.ws")


class ConnectionManager:
    def __init__(self) -> None:
        self.clients: set[WebSocket] = set()
        self.loop: Optional[asyncio.AbstractEventLoop] = None

    def bind(self, loop: asyncio.AbstractEventLoop) -> None:
        self.loop = loop

    async def connect(self, ws: WebSocket) -> None:
        await ws.accept()
        self.clients.add(ws)

    def disconnect(self, ws: WebSocket) -> None:
        self.clients.discard(ws)

    async def broadcast(self, message: dict) -> None:
        if not self.clients:
            return
        text = json.dumps(message, default=str)
        dead = []
        for ws in list(self.clients):
            try:
                await ws.send_text(text)
            except Exception:
                dead.append(ws)
        for ws in dead:
            self.disconnect(ws)

    def publish_threadsafe(self, message: dict) -> None:
        """Called from worker threads (background loops and sync endpoints)."""
        loop = self.loop
        if loop is not None and loop.is_running() and self.clients:
            asyncio.run_coroutine_threadsafe(self.broadcast(message), loop)


manager = ConnectionManager()
