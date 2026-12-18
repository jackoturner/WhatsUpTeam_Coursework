"""In-memory registry of live WebSocket connections.

One process only: connections are tracked per user and per conversation so a
new message can be pushed to every member who is currently connected, even
if their socket connected before the conversation was created. Sockets that
fail while sending are pruned instead of breaking the broadcast.
"""

import asyncio
import logging
from collections.abc import Iterable

from fastapi import WebSocket

from app.views.messaging import MessageView, WsOutgoingEvent

logger = logging.getLogger(__name__)


class ConnectionManager:
    def __init__(self) -> None:
        self._by_user: dict[int, set[WebSocket]] = {}
        self._by_conversation: dict[int, set[WebSocket]] = {}
        self._user_of: dict[WebSocket, int] = {}
        self._conversations_of: dict[WebSocket, set[int]] = {}
        self._lock = asyncio.Lock()

    async def connect(
        self,
        websocket: WebSocket,
        user_id: int,
        conversation_ids: Iterable[int] = (),
    ) -> None:
        """Accept the socket and register it for the user and their rooms."""
        await websocket.accept()
        async with self._lock:
            self._user_of[websocket] = user_id
            self._by_user.setdefault(user_id, set()).add(websocket)
            self._conversations_of.setdefault(websocket, set())
            self._subscribe_locked(websocket, conversation_ids)

    def _subscribe_locked(self, websocket: WebSocket, conversation_ids: Iterable[int]) -> None:
        rooms = self._conversations_of.setdefault(websocket, set())
        for conversation_id in conversation_ids:
            rooms.add(conversation_id)
            self._by_conversation.setdefault(conversation_id, set()).add(websocket)

    async def subscribe(
        self, websocket: WebSocket, conversation_ids: Iterable[int]
    ) -> None:
        async with self._lock:
            if websocket in self._user_of:
                self._subscribe_locked(websocket, conversation_ids)

    async def subscribe_user_conversations(
        self, websocket: WebSocket, conversation_ids: Iterable[int]
    ) -> None:
        """Subscribe a connected socket to all of the user's conversation rooms."""
        await self.subscribe(websocket, conversation_ids)

    async def disconnect(self, websocket: WebSocket) -> None:
        async with self._lock:
            user_id = self._user_of.pop(websocket, None)
            if user_id is not None:
                sockets = self._by_user.get(user_id, set())
                sockets.discard(websocket)
                if not sockets:
                    self._by_user.pop(user_id, None)
            for conversation_id in self._conversations_of.pop(websocket, set()):
                sockets = self._by_conversation.get(conversation_id, set())
                sockets.discard(websocket)
                if not sockets:
                    self._by_conversation.pop(conversation_id, None)

    def _recipients(
        self, conversation_id: int, member_ids: Iterable[int] | None
    ) -> list[WebSocket]:
        sockets = set(self._by_conversation.get(conversation_id, set()))
        for member_id in member_ids or ():
            sockets.update(self._by_user.get(member_id, set()))
        return list(sockets)

    async def broadcast_to_conversation(
        self,
        conversation_id: int,
        payload: dict,
        member_ids: Iterable[int] | None = None,
    ) -> None:
        """Send one JSON payload to a conversation room, pruning dead sockets."""
        for websocket in self._recipients(conversation_id, member_ids):
            try:
                await websocket.send_json(payload)
            except Exception:  # noqa: BLE001 - a dead socket must not break fan-out
                logger.debug("Pruning stale WebSocket connection", exc_info=True)
                await self.disconnect(websocket)

    async def broadcast_message_created(
        self,
        conversation_id: int,
        message: MessageView,
        sender_id: int,
        member_ids: Iterable[int] | None = None,
    ) -> None:
        """Push message.created, with is_mine set per receiving user."""
        for websocket in self._recipients(conversation_id, member_ids):
            recipient_id = self._user_of.get(websocket)
            if recipient_id is None:
                continue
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
