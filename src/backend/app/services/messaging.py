"""Conversations and messages. Every function checks membership in the caller's organisation."""

import time

from fastapi import HTTPException, status
from sqlalchemy import case, func, select
from sqlalchemy.orm import Session, aliased

from app.models.auth_session import AuthSession
from app.models.conversation import Conversation, ConversationMember
from app.models.message import Message
from app.models.stored_file import StoredFile
from app.models.user import User
from app.services.access import require_conversation_member
from app.services.file_storage import attachment_view
from app.views.files import StoredFileView
from app.views.messaging import (
    ContactView,
    ConversationView,
    MessageView,
    iso_utc,
)

DIRECT_NAME_FALLBACK = "Direct message"



def _conversation_views(
    db: Session, user: User, conversations: list[Conversation]
) -> list[ConversationView]:
    """Build sidebar views for many conversations with a fixed number of queries.

    Member counts, direct-message peer names and the latest message per
    conversation are each fetched in one batched query instead of one query
    per conversation.
    """
    if not conversations:
        return []
    conversation_ids = [conversation.id for conversation in conversations]

    member_counts = dict(
        db.execute(
            select(ConversationMember.conversation_id, func.count(ConversationMember.user_id))
            .where(ConversationMember.conversation_id.in_(conversation_ids))
            .group_by(ConversationMember.conversation_id)
        ).all()
    )

    peer_names: dict[int, str] = {}
    direct_ids = [c.id for c in conversations if c.kind == "direct"]
    if direct_ids:
        peer_names = dict(
            db.execute(
                select(ConversationMember.conversation_id, User.display_name)
                .join(User, User.id == ConversationMember.user_id)
                .where(
                    ConversationMember.conversation_id.in_(direct_ids),
                    ConversationMember.user_id != user.id,
                )
            ).all()
        )

    latest_ids = (
        select(
            func.max(Message.id).label("message_id"),
            func.max(case((Message.sender_id != user.id, Message.id))).label("received_id"),
        )
        .where(Message.conversation_id.in_(conversation_ids))
        .group_by(Message.conversation_id)
        .subquery()
    )
    latest_messages = {
        message.conversation_id: (message, received_id)
        for message, received_id in db.execute(
            select(Message, latest_ids.c.received_id)
            .join(latest_ids, latest_ids.c.message_id == Message.id)
        ).all()
    }

    views = []
    for conversation in conversations:
        latest, received_id = latest_messages.get(conversation.id, (None, None))
        if conversation.kind == "group":
            name = conversation.name or "Group"
        else:
            name = peer_names.get(conversation.id, DIRECT_NAME_FALLBACK)
        views.append(
            ConversationView(
                id=conversation.id,
                kind=conversation.kind,
                name=name,
                last_message=latest.body if latest is not None else None,
                last_message_at=iso_utc(latest.created_at) if latest is not None else None,
                last_message_id=latest.id if latest is not None else None,
                last_received_message_id=received_id,
                member_count=member_counts.get(conversation.id, 0),
            )
        )
    # Most recent activity first; conversations without messages go last.
    views.sort(key=lambda view: (view.last_message_id or 0, view.id), reverse=True)
    return views


def list_conversations(db: Session, user: User) -> list[ConversationView]:
    conversations = db.scalars(
        select(Conversation)
        .join(ConversationMember, ConversationMember.conversation_id == Conversation.id)
        .where(
            ConversationMember.user_id == user.id,
            Conversation.organisation_id == user.organisation_id,
        )
    ).all()
    return _conversation_views(db, user, list(conversations))


def list_contacts(db: Session, user: User) -> list[ContactView]:
    contacts = db.scalars(
        select(User)
        .where(
            User.organisation_id == user.organisation_id,
            User.is_active.is_(True),
            User.id != user.id,
        )
        .order_by(User.display_name, User.id)
    ).all()
    return [
        ContactView(
            id=contact.id,
            username=contact.username,
            email=contact.email,
            display_name=contact.display_name,
            role=contact.role,
            avatar_url=contact.avatar_url,
        )
        for contact in contacts
    ]


def start_direct_conversation(db: Session, user: User, contact_id: int) -> ConversationView:
    contact = db.scalar(
        select(User).where(
            User.id == contact_id,
            User.organisation_id == user.organisation_id,
            User.is_active.is_(True),
        )
    )
    if contact is None or contact.id == user.id:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Contact not found.")

    first_member = aliased(ConversationMember)
    second_member = aliased(ConversationMember)
    existing = db.scalar(
        select(Conversation)
        .join(first_member, first_member.conversation_id == Conversation.id)
        .join(second_member, second_member.conversation_id == Conversation.id)
        .where(
            Conversation.organisation_id == user.organisation_id,
            Conversation.kind == "direct",
            first_member.user_id == user.id,
            second_member.user_id == contact.id,
        )
    )
    if existing is not None:
        return _conversation_views(db, user, [existing])[0]

    conversation = Conversation(
        organisation_id=user.organisation_id,
        kind="direct",
        name=None,
        created_at=int(time.time()),
    )
    db.add(conversation)
    db.flush()
    db.add_all(
        [
            ConversationMember(conversation_id=conversation.id, user_id=user.id),
            ConversationMember(conversation_id=conversation.id, user_id=contact.id),
        ]
    )
    db.commit()
    db.refresh(conversation)
    return _conversation_views(db, user, [conversation])[0]


def conversation_session_ids(db: Session, conversation_id: int) -> list[str]:
    """Read live sessions for current members after the event has been committed."""
    # Building the message response can start a new repeatable-read snapshot.
    db.rollback()
    with db.begin():
        query = (
            select(AuthSession.token_hash)
            .join(User, User.id == AuthSession.user_id)
            .join(ConversationMember, ConversationMember.user_id == User.id)
            .join(Conversation, Conversation.id == ConversationMember.conversation_id)
            .where(
                ConversationMember.conversation_id == conversation_id,
                User.organisation_id == Conversation.organisation_id,
                User.is_active.is_(True),
                AuthSession.expires_at > int(time.time()),
                AuthSession.mfa_verified.is_(True),
            )
        )
        return list(db.scalars(query))


def list_messages(
    db: Session,
    user: User,
    conversation_id: int,
    limit: int = 50,
    before_id: int | None = None,
) -> list[MessageView]:
    """Newest page of history, returned oldest first for display.

    Pass before_id (the oldest message id already loaded) to page backwards.
    Non-members get 404 so conversation existence is not leaked.
    """
    conversation = require_conversation_member(db, user, conversation_id)
    query = (
        select(Message, User.display_name)
        .join(User, User.id == Message.sender_id)
        .where(Message.conversation_id == conversation.id)
    )
    if before_id is not None:
        query = query.where(Message.id < before_id)
    rows = db.execute(query.order_by(Message.id.desc()).limit(limit)).all()
    messages = [message for message, _ in reversed(rows)]
    attachment_map: dict[int, list[StoredFileView]] = {}
    if messages:
        attached_files = db.scalars(
            select(StoredFile)
            .where(StoredFile.message_id.in_([message.id for message in messages]))
            .order_by(StoredFile.id)
        ).all()
        for stored_file in attached_files:
            if stored_file.message_id is not None:
                attachment_map.setdefault(stored_file.message_id, []).append(
                    attachment_view(stored_file)
                )
    return [
        MessageView(
            id=message.id,
            conversation_id=message.conversation_id,
            author_name=author_name,
            body=message.body,
            created_at=iso_utc(message.created_at),
            is_mine=message.sender_id == user.id,
            attachments=attachment_map.get(message.id, []),
        )
        for message, author_name in reversed(rows)
    ]


def send_message(db: Session, user: User, conversation_id: int, body: str) -> MessageView:
    conversation = require_conversation_member(db, user, conversation_id)
    message = Message(
        conversation_id=conversation.id,
        sender_id=user.id,
        body=body,
        created_at=int(time.time()),
    )
    db.add(message)
    db.commit()
    db.refresh(message)
    return MessageView(
        id=message.id,
        conversation_id=message.conversation_id,
        author_name=user.display_name,
        body=message.body,
        created_at=iso_utc(message.created_at),
        is_mine=True,
    )

