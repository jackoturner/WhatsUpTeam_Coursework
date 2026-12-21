"""In-memory registry of WebSocket connections bound to login sessions."""

import asyncio
import logging
from collections.abc import Iterable

from fastapi import WebSocket

from app.views.messaging import MessageView, WsOutgoingEvent

logger = logging.getLogger(__name__)


class ConnectionManager:
    def __init__(self) -> None:
        self._by_session: dict[str, set[WebSocket]] = {}
        self._identity: dict[WebSocket, tuple[int, str]] = {}
        self._lock = asyncio.Lock()

    async def connect(self, websocket: WebSocket, user_id: int, session_id: str) -> None:
        await websocket.accept()
        async with self._lock:
            self._identity[websocket] = user_id, session_id
            self._by_session.setdefault(session_id, set()).add(websocket)

    async def disconnect(self, websocket: WebSocket) -> None:
        async with self._lock:
            identity = self._identity.pop(websocket, None)
            if identity is not None:
                _, session_id = identity
                sockets = self._by_session[session_id]
                sockets.discard(websocket)
                if not sockets:
                    del self._by_session[session_id]

    async def broadcast_message_created(
        self,
        message: MessageView,
        sender_id: int,
        session_ids: Iterable[str],
    ) -> None:
        """Push messages only to the supplied authorized sessions."""
        sockets = {
            websocket
            for session_id in session_ids
            for websocket in self._by_session.get(session_id, ())
        }
        for websocket in sockets:
            identity = self._identity.get(websocket)
            if identity is None:
                continue
            recipient_id, _ = identity
            personalised = message.model_copy(
                update={"is_mine": recipient_id == sender_id}
            )
            event = WsOutgoingEvent(type="message.created", message=personalised)
            try:
                await websocket.send_json(event.model_dump(exclude_none=True))
            except Exception:  # noqa: BLE001 - a dead socket must not break fan-out
                logger.debug("Pruning stale WebSocket connection", exc_info=True)
                await self.disconnect(websocket)


manager = ConnectionManager()
# Alias matching the name used in the implementation plan.
ws_manager = manager
