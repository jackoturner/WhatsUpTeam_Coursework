"""Real-time chat over WebSocket at /api/ws/chat.

Authentication reuses the HttpOnly session_token cookie set at login, so the
browser sends it automatically on the upgrade request and no token ever
appears in JavaScript. Incoming frames are validated, saved through the same
messaging service as REST sends (membership is re-checked per message), and
broadcast to connected conversation members as message.created events.
"""

import logging
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, WebSocket, WebSocketDisconnect, status
from pydantic import ValidationError
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.database import get_db
from app.models.conversation import Conversation, ConversationMember
from app.services import messaging
from app.services.auth import authenticate_websocket
from app.services.ws_manager import manager
from app.views.messaging import WsIncomingFrame, WsOutgoingEvent

logger = logging.getLogger(__name__)

router = APIRouter(tags=["chat-websocket"])


async def _send_error(websocket: WebSocket, detail: str) -> None:
    event = WsOutgoingEvent(type="error", detail=detail)
    await websocket.send_json(event.model_dump(exclude_none=True))


@router.websocket("/ws/chat")
async def chat_websocket(
    websocket: WebSocket,
    db: Annotated[Session, Depends(get_db)],
) -> None:
    user = authenticate_websocket(db, websocket)
    if user is None:
        await websocket.close(code=status.WS_1008_POLICY_VIOLATION)
        return

    conversation_ids = db.scalars(
        select(Conversation.id)
        .join(ConversationMember, ConversationMember.conversation_id == Conversation.id)
        .where(
            ConversationMember.user_id == user.id,
            Conversation.organisation_id == user.organisation_id,
        )
    ).all()
    await manager.connect(websocket, user.id, conversation_ids)
    try:
        while True:
            try:
                payload = await websocket.receive_json()
            except ValueError:
                await _send_error(websocket, "Invalid message frame.")
                continue
            try:
                frame = WsIncomingFrame.model_validate(payload)
            except ValidationError:
                await _send_error(websocket, "Invalid message frame.")
                continue
            try:
                message = messaging.send_message(
                    db, user, frame.conversation_id, frame.body
                )
            except HTTPException as exc:
                await _send_error(websocket, str(exc.detail))
                continue
            await manager.subscribe(websocket, [frame.conversation_id])
            await manager.broadcast_message_created(
                frame.conversation_id,
                message,
                sender_id=user.id,
                member_ids=messaging.conversation_member_ids(db, frame.conversation_id),
            )
    except WebSocketDisconnect:
        pass
    finally:
        await manager.disconnect(websocket)
