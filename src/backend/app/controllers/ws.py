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
from fastapi.concurrency import run_in_threadpool
from pydantic import ValidationError
from sqlalchemy.orm import Session

from app.database import get_db
from app.services import messaging
from app.services.access import client_ip
from app.services.audit import identify_actor, record_outcome
from app.services.auth import authenticate_websocket
from app.services.ws_manager import manager
from app.views.messaging import WsIncomingFrame, WsOutgoingEvent

logger = logging.getLogger(__name__)

router = APIRouter(tags=["chat-websocket"])


async def _send_error(websocket: WebSocket, detail: str) -> None:
    event = WsOutgoingEvent(type="error", detail=detail)
    await websocket.send_json(event.model_dump(exclude_none=True))


async def _audit_socket_denial(
    websocket: WebSocket, event_type: str, reason_code: str, conversation_id: int | None = None
) -> None:
    if conversation_id is not None and conversation_id > 2_147_483_647:
        conversation_id = None
    await run_in_threadpool(
        record_outcome,
        websocket, event_type=event_type, outcome="denied", reason_code=reason_code,
        source_ip=client_ip(websocket), details="WebSocket chat action rejected.",
        target_type="conversation" if conversation_id is not None else None, target_id=conversation_id,
    )


@router.websocket("/ws/chat")
async def chat_websocket(
    websocket: WebSocket,
    db: Annotated[Session, Depends(get_db)],
) -> None:
    authenticated = authenticate_websocket(db, websocket)
    if authenticated is None:
        db.rollback()
        await _audit_socket_denial(websocket, "websocket_access_denied", "authentication_required")
        await websocket.close(code=status.WS_1008_POLICY_VIOLATION)
        return

    user, session_id = authenticated
    user_id = user.id
    identify_actor(websocket, db, user)
    db.rollback()
    await manager.connect(websocket, user_id, session_id)
    try:
        while True:
            try:
                payload = await websocket.receive_json()
            except ValueError:
                await _audit_socket_denial(websocket, "websocket_frame_rejected", "validation_failed")
                await _send_error(websocket, "Invalid message frame.")
                continue
            try:
                frame = WsIncomingFrame.model_validate(payload)
            except ValidationError:
                await _audit_socket_denial(websocket, "websocket_frame_rejected", "validation_failed")
                await _send_error(websocket, "Invalid message frame.")
                continue
            authenticated = authenticate_websocket(db, websocket)
            if authenticated is None or authenticated[1] != session_id:
                db.rollback()
                await _audit_socket_denial(websocket, "websocket_access_denied", "session_invalid_or_revoked")
                await websocket.close(code=status.WS_1008_POLICY_VIOLATION)
                return
            user, _ = authenticated
            identify_actor(websocket, db, user)
            try:
                message = messaging.send_message(
                    db, user, frame.conversation_id, frame.body
                )
            except HTTPException as exc:
                db.rollback()
                reason = "resource_unavailable" if exc.status_code == 404 else "request_rejected"
                await _audit_socket_denial(websocket, "websocket_message_denied", reason, frame.conversation_id)
                await _send_error(websocket, str(exc.detail))
                continue
            await manager.broadcast_message_created(
                message,
                sender_id=user_id,
                session_ids=messaging.conversation_session_ids(db, frame.conversation_id),
            )
    except WebSocketDisconnect:
        pass
    finally:
        await manager.disconnect(websocket)
