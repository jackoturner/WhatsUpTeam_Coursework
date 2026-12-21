"""Group conversations.

MVP rule: any authenticated employee may create a group with colleagues from
their own organisation. Managers can edit existing groups. Granting access
to an existing group requires approval from a current member.
"""

import time

from fastapi import HTTPException, status
from sqlalchemy import or_, select
from sqlalchemy.orm import Session, aliased

from app.models.conversation import Conversation, ConversationMember, GroupManagerAssignment, GroupMembershipRequest
from app.models.user import User
from app.services.access import require_org_admin
from app.services.audit import record_event
from app.views.messaging import GroupMembershipRequestView, GroupMemberView, GroupView


def _can_manage(db: Session, user: User, group_id: int, *, lock: bool = False) -> bool:
    if user.role == "org_admin":
        return True
    if user.role != "group_manager":
        return False
    return db.get(GroupManagerAssignment, (group_id, user.id), with_for_update=lock) is not None


def _group_view(db: Session, group: Conversation, user: User) -> GroupView:
    members = db.scalars(
        select(User)
        .join(ConversationMember, ConversationMember.user_id == User.id)
        .where(
            ConversationMember.conversation_id == group.id,
            User.organisation_id == group.organisation_id,
        )
        .order_by(User.display_name, User.id)
    ).all()
    is_member = any(member.id == user.id for member in members)
    requester = aliased(User)
    requests = db.execute(
        select(GroupMembershipRequest, User, requester.username)
        .join(User, User.id == GroupMembershipRequest.user_id)
        .join(requester, requester.id == GroupMembershipRequest.requested_by_user_id)
        .where(
            GroupMembershipRequest.conversation_id == group.id,
            User.organisation_id == group.organisation_id,
            requester.organisation_id == group.organisation_id,
        )
        .order_by(GroupMembershipRequest.id)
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
        can_manage=_can_manage(db, user, group.id),
        manager_ids=list(db.scalars(
            select(GroupManagerAssignment.user_id).where(GroupManagerAssignment.conversation_id == group.id)
        )) if user.role == "org_admin" else [],
        is_member=is_member,
        membership_requests=[
            GroupMembershipRequestView(
                id=pending.id,
                user_id=candidate.id,
                username=candidate.username,
                display_name=candidate.display_name,
                requested_by=requested_by,
                can_review=is_member and pending.requested_by_user_id != user.id,
            )
            for pending, candidate, requested_by in requests
        ],
    )


def list_groups(db: Session, user: User, *, include_managed: bool = False) -> list[GroupView]:
    query = select(Conversation).where(
        Conversation.kind == "group",
        Conversation.organisation_id == user.organisation_id,
    )
    if not (include_managed and user.role == "org_admin"):
        joined = select(ConversationMember.conversation_id).where(ConversationMember.user_id == user.id)
        visible = Conversation.id.in_(joined)
        if include_managed and user.role == "group_manager":
            assigned = select(GroupManagerAssignment.conversation_id).where(GroupManagerAssignment.user_id == user.id)
            visible = or_(visible, Conversation.id.in_(assigned))
        query = query.where(visible)
    groups = db.scalars(query.order_by(Conversation.name, Conversation.id)).all()
    return [_group_view(db, group, user) for group in groups]


def _group_for_update(db: Session, user: User, group_id: int) -> Conversation:
    # Serialize membership changes and reviews for the same group.
    group = db.scalar(
        select(Conversation).where(
            Conversation.id == group_id,
            Conversation.kind == "group",
            Conversation.organisation_id == user.organisation_id,
        ).with_for_update()
    )
    if group is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Group not found.")
    return group


def _managed_group_for_update(db: Session, user: User, group_id: int) -> Conversation:
    if user.role not in {"group_manager", "org_admin"}:
        raise HTTPException(status_code=403, detail="Group management access required.")
    group = _group_for_update(db, user, group_id)
    if not _can_manage(db, user, group_id, lock=True):
        raise HTTPException(status_code=404, detail="Group not found.")
    return group


def _members_for_update(db: Session, group_id: int) -> dict[int, ConversationMember]:
    members = db.scalars(
        select(ConversationMember).where(
            ConversationMember.conversation_id == group_id,
        ).with_for_update()
    )
    return {member.user_id: member for member in members}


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
    if user.role == "group_manager":
        db.add(GroupManagerAssignment(conversation_id=group.id, user_id=user.id))
    record_event(
        db,
        event_type="group_created",
        organisation_id=user.organisation_id,
        actor_user_id=user.id,
        source_ip=source_ip,
        details=f"Group {group.id} created with {len(members)} members.",
        target_type="conversation", target_id=group.id,
    )
    db.commit()
    db.refresh(group)
    return _group_view(db, group, user)


def rename_group(db: Session, user: User, group_id: int, name: str, source_ip: str) -> GroupView:
    group = _managed_group_for_update(db, user, group_id)
    group.name = name
    record_event(
        db,
        event_type="group_renamed",
        organisation_id=user.organisation_id,
        actor_user_id=user.id,
        source_ip=source_ip,
        details=f"Group {group.id} renamed.",
        target_type="conversation", target_id=group.id,
    )
    db.commit()
    db.refresh(group)
    return _group_view(db, group, user)


def request_group_members(
    db: Session,
    user: User,
    group_id: int,
    member_ids: list[int],
    source_ip: str,
) -> GroupView:
    group = _managed_group_for_update(db, user, group_id)
    current_members = _members_for_update(db, group_id)
    candidates = db.scalars(
        select(User.id).where(
            User.id.in_(member_ids),
            User.organisation_id == user.organisation_id,
            User.is_active.is_(True),
        ).with_for_update()
    ).all()
    if len(candidates) != len(member_ids):
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="One or more group members were not found.")

    pending_ids = set(
        db.scalars(
            select(GroupMembershipRequest.user_id).where(
                GroupMembershipRequest.conversation_id == group_id,
            ).with_for_update()
        )
    )
    new_requests = sorted(set(candidates) - current_members.keys() - pending_ids)
    db.add_all(
        GroupMembershipRequest(conversation_id=group_id, user_id=candidate_id, requested_by_user_id=user.id)
        for candidate_id in new_requests
    )
    for candidate_id in new_requests:
        record_event(
            db,
            event_type="group_membership_requested",
            organisation_id=user.organisation_id,
            actor_user_id=user.id,
            source_ip=source_ip,
            details=f"Membership requested for user {candidate_id} in group {group_id}.",
            target_type="conversation", target_id=group_id,
        )
    db.commit()
    return _group_view(db, group, user)


def review_group_membership(
    db: Session,
    user: User,
    group_id: int,
    request_id: int,
    approve: bool,
    source_ip: str,
) -> GroupView:
    group = _group_for_update(db, user, group_id)
    current_members = _members_for_update(db, group_id)
    is_member = user.id in current_members
    if not is_member and (approve or not _can_manage(db, user, group_id, lock=True)):
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Group not found.")
    pending = db.scalar(
        select(GroupMembershipRequest).where(
            GroupMembershipRequest.id == request_id,
            GroupMembershipRequest.conversation_id == group_id,
        ).with_for_update()
    )
    if pending is None or (not is_member and pending.requested_by_user_id != user.id):
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Membership request not found.")
    is_requester = pending.requested_by_user_id == user.id
    if approve and is_requester:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Another group member must approve this request.")

    decision = "withdrawn" if is_requester else "declined"
    if approve:
        candidate_id = db.scalar(
            select(User.id).where(
                User.id == pending.user_id,
                User.organisation_id == group.organisation_id,
                User.is_active.is_(True),
            ).with_for_update()
        )
        if candidate_id is None:
            raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="This account is no longer eligible to join.")
        db.add(ConversationMember(conversation_id=group_id, user_id=candidate_id))
        decision = "approved"

    record_event(
        db,
        event_type="group_members_added" if approve else f"group_membership_{decision}",
        organisation_id=user.organisation_id,
        actor_user_id=user.id,
        source_ip=source_ip,
        details=(
            f"Membership for user {pending.user_id} in group {group_id} {decision}. "
            f"Requested by user {pending.requested_by_user_id}."
        ),
        target_type="conversation", target_id=group_id,
    )
    db.delete(pending)
    db.commit()
    return _group_view(db, group, user)


def remove_group_member(
    db: Session,
    user: User,
    group_id: int,
    member_id: int,
    source_ip: str,
) -> GroupView:
    group = _managed_group_for_update(db, user, group_id)
    members = _members_for_update(db, group_id)
    membership = members.get(member_id)
    if membership is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Group member not found.")
    if len(members) <= 1:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="A group must have at least one member.")
    db.delete(membership)
    record_event(
        db,
        event_type="group_member_removed",
        organisation_id=user.organisation_id,
        actor_user_id=user.id,
        source_ip=source_ip,
        details=f"User {member_id} removed from group {group_id}.",
        target_type="conversation", target_id=group_id,
    )
    db.commit()
    return _group_view(db, group, user)


def set_group_manager(
    db: Session,
    user: User,
    group_id: int,
    manager_id: int,
    assigned: bool,
    source_ip: str,
) -> GroupView:
    require_org_admin(user)
    group = _group_for_update(db, user, group_id)
    assignment = db.get(GroupManagerAssignment, (group_id, manager_id), with_for_update=True)
    if assigned and assignment is None:
        candidate = db.scalar(select(User.id).where(
            User.id == manager_id,
            User.organisation_id == user.organisation_id,
            User.role == "group_manager",
            User.is_active.is_(True),
        ).with_for_update())
        if candidate is None:
            raise HTTPException(status_code=404, detail="Group manager not found.")
        db.add(GroupManagerAssignment(conversation_id=group_id, user_id=manager_id))
    elif not assigned and assignment is not None:
        db.delete(assignment)
    else:
        db.commit()
        return _group_view(db, group, user)
    record_event(
        db,
        event_type="group_manager_assigned" if assigned else "group_manager_removed",
        organisation_id=user.organisation_id,
        actor_user_id=user.id,
        source_ip=source_ip,
        details=f"Group {group_id} management assignment for user {manager_id} set to {assigned}.",
        target_type="conversation", target_id=group_id,
    )
    db.commit()
    return _group_view(db, group, user)
