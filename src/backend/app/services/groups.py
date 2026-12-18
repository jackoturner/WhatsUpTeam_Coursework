"""Group conversations.

MVP rule: any authenticated employee may create a group with colleagues from
their own organisation. Renaming a group and changing its membership still
require a group_manager or org_admin.
"""

import time

from fastapi import HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.conversation import Conversation, ConversationMember
from app.models.user import User
from app.services.access import require_group_manager
from app.services.audit import record_event
from app.views.messaging import GroupMemberView, GroupView


def _group_view(db: Session, group: Conversation, user: User) -> GroupView:
    members = db.scalars(
        select(User)
        .join(ConversationMember, ConversationMember.user_id == User.id)
        .where(ConversationMember.conversation_id == group.id)
        .order_by(User.display_name, User.id)
    ).all()
    return GroupView(
        id=group.id,
        name=group.name or "Group",
        members=[
            GroupMemberView(
                user_id=member.id,
                username=member.username,
                display_name=member.display_name,
                role=member.role,
            )
            for member in members
        ],
        can_manage=user.role in {"group_manager", "org_admin"},
    )


def list_groups(db: Session, user: User) -> list[GroupView]:
    groups = db.scalars(
        select(Conversation)
        .join(ConversationMember, ConversationMember.conversation_id == Conversation.id)
        .where(
            Conversation.kind == "group",
            Conversation.organisation_id == user.organisation_id,
            ConversationMember.user_id == user.id,
        )
        .order_by(Conversation.name, Conversation.id)
    ).all()
    return [_group_view(db, group, user) for group in groups]


def create_group(
    db: Session,
    user: User,
    name: str,
    member_ids: list[int],
    source_ip: str,
) -> GroupView:
    requested_ids = set(member_ids)
    requested_ids.add(user.id)
    members = db.scalars(
        select(User).where(
            User.id.in_(requested_ids),
            User.organisation_id == user.organisation_id,
            User.is_active.is_(True),
        )
    ).all()
    if len(members) != len(requested_ids):
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="One or more group members were not found.")

    group = Conversation(
        organisation_id=user.organisation_id,
        kind="group",
        name=name,
        created_at=int(time.time()),
    )
    db.add(group)
    db.flush()
    db.add_all(
        ConversationMember(conversation_id=group.id, user_id=member.id)
        for member in members
    )
    record_event(
        db,
        event_type="group_created",
        organisation_id=user.organisation_id,
        actor_user_id=user.id,
        source_ip=source_ip,
        details=f"Group {group.id} created with {len(members)} members.",
    )
    db.commit()
    db.refresh(group)
    return _group_view(db, group, user)


def rename_group(db: Session, user: User, group_id: int, name: str, source_ip: str) -> GroupView:
    require_group_manager(user)
    group = db.scalar(
        select(Conversation).where(
            Conversation.id == group_id,
            Conversation.kind == "group",
            Conversation.organisation_id == user.organisation_id,
        )
    )
    if group is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Group not found.")
    group.name = name
    record_event(
        db,
        event_type="group_renamed",
        organisation_id=user.organisation_id,
        actor_user_id=user.id,
        source_ip=source_ip,
        details=f"Group {group.id} renamed.",
    )
    db.commit()
    db.refresh(group)
    return _group_view(db, group, user)


def add_group_members(
    db: Session,
    user: User,
    group_id: int,
    member_ids: list[int],
    source_ip: str,
) -> GroupView:
    require_group_manager(user)
    group = db.scalar(
        select(Conversation).where(
            Conversation.id == group_id,
            Conversation.kind == "group",
            Conversation.organisation_id == user.organisation_id,
        )
    )
    if group is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Group not found.")
    members = db.scalars(
        select(User).where(
            User.id.in_(member_ids),
            User.organisation_id == user.organisation_id,
            User.is_active.is_(True),
        )
    ).all()
    if len(members) != len(member_ids):
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="One or more group members were not found.")

    current_ids = set(
        db.scalars(
            select(ConversationMember.user_id).where(
                ConversationMember.conversation_id == group.id
            )
        ).all()
    )
    new_members = [member for member in members if member.id not in current_ids]
    db.add_all(
        ConversationMember(conversation_id=group.id, user_id=member.id)
        for member in new_members
    )
    if new_members:
        record_event(
            db,
            event_type="group_members_added",
            organisation_id=user.organisation_id,
            actor_user_id=user.id,
            source_ip=source_ip,
            details=f"{len(new_members)} member(s) added to group {group.id}.",
        )
    db.commit()
    return _group_view(db, group, user)


def remove_group_member(
    db: Session,
    user: User,
    group_id: int,
    member_id: int,
    source_ip: str,
) -> GroupView:
    require_group_manager(user)
    group = db.scalar(
        select(Conversation).where(
            Conversation.id == group_id,
            Conversation.kind == "group",
            Conversation.organisation_id == user.organisation_id,
        )
    )
    if group is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Group not found.")
    membership = db.get(ConversationMember, (group.id, member_id))
    if membership is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Group member not found.")
    member_count = db.query(ConversationMember).filter_by(conversation_id=group.id).count()
    if member_count <= 1:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="A group must have at least one member.")
    db.delete(membership)
    record_event(
        db,
        event_type="group_member_removed",
        organisation_id=user.organisation_id,
        actor_user_id=user.id,
        source_ip=source_ip,
        details=f"Member removed from group {group.id}.",
    )
    db.commit()
    return _group_view(db, group, user)
