import logging
from typing import Dict, Set

from fastapi import APIRouter, WebSocket, WebSocketDisconnect

logger = logging.getLogger(__name__)
router = APIRouter()


class ConnectionManager:
    """Manages active WebSocket connections for live status and CAPTCHA notifications."""

    def __init__(self) -> None:
        self.active_connections: Dict[str, Set[WebSocket]] = {}

    async def connect(self, channel: str, websocket: WebSocket) -> None:
        await websocket.accept()
        self.active_connections.setdefault(channel, set()).add(websocket)
        logger.info("WebSocket connected on channel '%s'", channel)

    def disconnect(self, channel: str, websocket: WebSocket) -> None:
        connections = self.active_connections.get(channel)
        if connections and websocket in connections:
            connections.remove(websocket)
            if not connections:
                self.active_connections.pop(channel, None)
        logger.info("WebSocket disconnected from channel '%s'", channel)

    async def broadcast(self, channel: str, message: dict) -> None:
        for connection in list(self.active_connections.get(channel, set())):
            try:
                await connection.send_json(message)
            except Exception:
                self.disconnect(channel, connection)


ws_manager = ConnectionManager()


@router.websocket("/ws/{channel}")
async def websocket_endpoint(websocket: WebSocket, channel: str = "system") -> None:
    """Live WebSocket channel for real-time automation updates."""
    await ws_manager.connect(channel, websocket)
    await websocket.send_json({"event": "connected", "channel": channel})
    try:
        while True:
            data = await websocket.receive_text()
            if data == "ping":
                await websocket.send_json({"event": "pong", "channel": channel})
    except WebSocketDisconnect:
        ws_manager.disconnect(channel, websocket)

