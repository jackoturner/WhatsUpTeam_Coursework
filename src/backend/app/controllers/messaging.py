from typing import Annotated

from fastapi import APIRouter, Depends, Path, Query, Request, status
from sqlalchemy.orm import Session

from app.database import get_db
from app.services import groups, messaging
from app.services.access import client_ip
from app.services.auth import current_user, verify_csrf
from app.services.ws_manager import manager
from app.views.messaging import (
    ContactList,
    ConversationList,
    ConversationView,
    CreateGroupRequest,
    GroupList,
    GroupManagerRequest,
    GroupMembersRequest,
    GroupMembershipReviewRequest,
    GroupNameRequest,
    GroupView,
    MessageList,
    MessageView,
    StartDirectRequest,
    SendMessageRequest,
)

router = APIRouter(tags=["messaging"])


@router.get("/contacts", response_model=ContactList)
def list_contacts(request: Request, db: Annotated[Session, Depends(get_db)]) -> ContactList:
    user = current_user(db, request)
    return ContactList(contacts=messaging.list_contacts(db, user))


@router.get("/conversations", response_model=ConversationList)
def list_conversations(request: Request, db: Annotated[Session, Depends(get_db)]) -> ConversationList:
    user = current_user(db, request)
    return ConversationList(conversations=messaging.list_conversations(db, user))


@router.post(
    "/conversations/direct",
    response_model=ConversationView,
    dependencies=[Depends(verify_csrf)],
)
def start_direct_conversation(
    payload: StartDirectRequest,
    request: Request,
    db: Annotated[Session, Depends(get_db)],
) -> ConversationView:
    user = current_user(db, request)
    return messaging.start_direct_conversation(db, user, payload.contact_id)


@router.get("/groups", response_model=GroupList)
def list_groups(
    request: Request,
    db: Annotated[Session, Depends(get_db)],
    include_managed: bool = False,
) -> GroupList:
    user = current_user(db, request)
    return GroupList(groups=groups.list_groups(db, user, include_managed=include_managed))


@router.post(
    "/groups",
    response_model=GroupView,
    status_code=status.HTTP_201_CREATED,
    dependencies=[Depends(verify_csrf)],
)
def create_group(
    payload: CreateGroupRequest,
    request: Request,
    db: Annotated[Session, Depends(get_db)],
) -> GroupView:
    user = current_user(db, request)
    return groups.create_group(db, user, payload.name, payload.member_ids, client_ip(request))


@router.patch(
    "/groups/{group_id}",
    response_model=GroupView,
    dependencies=[Depends(verify_csrf)],
)
def rename_group(
    group_id: int,
    payload: GroupNameRequest,
    request: Request,
    db: Annotated[Session, Depends(get_db)],
) -> GroupView:
    user = current_user(db, request)
    return groups.rename_group(db, user, group_id, payload.name, client_ip(request))


@router.post(
    "/groups/{group_id}/members",
    response_model=GroupView,
    dependencies=[Depends(verify_csrf)],
)
def request_group_members(
    group_id: int,
    payload: GroupMembersRequest,
    request: Request,
    db: Annotated[Session, Depends(get_db)],
) -> GroupView:
    user = current_user(db, request)
    return groups.request_group_members(db, user, group_id, payload.member_ids, client_ip(request))


@router.patch(
    "/groups/{group_id}/member-requests/{request_id}",
    response_model=GroupView,
    dependencies=[Depends(verify_csrf)],
)
def review_group_membership(
    group_id: Annotated[int, Path(ge=1)],
    request_id: Annotated[int, Path(ge=1)],
    payload: GroupMembershipReviewRequest,
    request: Request,
    db: Annotated[Session, Depends(get_db)],
) -> GroupView:
    user = current_user(db, request)
    return groups.review_group_membership(
        db, user, group_id, request_id, payload.decision == "approve", client_ip(request)
    )


@router.delete(
    "/groups/{group_id}/members/{member_id}",
    response_model=GroupView,
    dependencies=[Depends(verify_csrf)],
)
def remove_group_member(
    group_id: int,
    member_id: int,
    request: Request,
    db: Annotated[Session, Depends(get_db)],
) -> GroupView:
    user = current_user(db, request)
    return groups.remove_group_member(db, user, group_id, member_id, client_ip(request))


@router.put(
    "/groups/{group_id}/managers/{manager_id}",
    response_model=GroupView,
    dependencies=[Depends(verify_csrf)],
)
def set_group_manager(
    group_id: Annotated[int, Path(ge=1)],
    manager_id: Annotated[int, Path(ge=1)],
    payload: GroupManagerRequest,
    request: Request,
    db: Annotated[Session, Depends(get_db)],
) -> GroupView:
    user = current_user(db, request)
    return groups.set_group_manager(db, user, group_id, manager_id, payload.assigned, client_ip(request))


@router.get("/conversations/{conversation_id}/messages", response_model=MessageList)
def list_messages(
    conversation_id: int,
    request: Request,
    db: Annotated[Session, Depends(get_db)],
    limit: Annotated[int, Query(ge=1, le=100)] = 50,
    before_id: Annotated[int | None, Query(ge=1)] = None,
) -> MessageList:
    user = current_user(db, request)
    return MessageList(
        messages=messaging.list_messages(db, user, conversation_id, limit, before_id)
    )


@router.post(
    "/conversations/{conversation_id}/messages",
    response_model=MessageView,
    status_code=status.HTTP_201_CREATED,
    dependencies=[Depends(verify_csrf)],
)
async def send_message(
    conversation_id: int,
    payload: SendMessageRequest,
    request: Request,
    db: Annotated[Session, Depends(get_db)],
) -> MessageView:
    user = current_user(db, request)
    message = messaging.send_message(db, user, conversation_id, payload.body)
    # The message is committed; push it to connected members in real time.
    await manager.broadcast_message_created(
        message,
        sender_id=user.id,
        session_ids=messaging.conversation_session_ids(db, conversation_id),
    )
    return message

