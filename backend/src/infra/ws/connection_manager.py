import logging
from collections import defaultdict

from fastapi import WebSocket

logger = logging.getLogger(__name__)


class ConnectionManager:
    """In-memory WebSocket connection manager.

    Manages per-conversation rooms. For multi-worker deployments,
    replace with Redis pub/sub.
    """

    def __init__(self) -> None:
        self._rooms: dict[str, set[WebSocket]] = defaultdict(set)

    async def connect(self, conversation_id: str, websocket: WebSocket) -> None:
        await websocket.accept()
        self._rooms[conversation_id].add(websocket)
        logger.info("WS connected: conversation=%s", conversation_id)

    async def disconnect(self, conversation_id: str, websocket: WebSocket) -> None:
        self._rooms[conversation_id].discard(websocket)
        if not self._rooms[conversation_id]:
            del self._rooms[conversation_id]
        logger.info("WS disconnected: conversation=%s", conversation_id)

    async def broadcast(self, conversation_id: str, data: dict) -> None:
        dead: list[WebSocket] = []
        for ws in self._rooms.get(conversation_id, set()):
            try:
                await ws.send_json(data)
            except Exception:
                dead.append(ws)
        for ws in dead:
            self._rooms[conversation_id].discard(ws)

    async def close_room(self, conversation_id: str) -> None:
        for ws in list(self._rooms.get(conversation_id, set())):
            try:
                await ws.close(code=1000, reason="conversation_closed")
            except Exception:
                pass
        self._rooms.pop(conversation_id, None)


manager = ConnectionManager()
