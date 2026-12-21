"""Message reporting plus organisation-admin views of reports and audit events."""

import re
import time

from fastapi import HTTPException, status
from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session, aliased

from app.models.audit_event import AuditEvent
from app.models.conversation import Conversation, ConversationMember
from app.models.message import Message
from app.models.message_report import MessageReport
from app.models.user import User
from app.services.access import require_conversation_member, require_security_reviewer
from app.services.audit import Outcome, record_event, record_platform_event, record_report_access
from app.services.retention import audit_cutoff, report_cutoff
from app.views.messaging import iso_utc
from app.views.reporting import (
    AuditEventList,
    AuditEventView,
    ReportableView,
    ReportList,
    ReportView,
)

Reporter = aliased(User)
Reviewer = aliased(User)


def _report_query(admin: User, cutoff: int):
    return (
        select(MessageReport, Message, Conversation, Reporter, Reviewer.username)
        .join(Message, Message.id == MessageReport.message_id)
        .join(Conversation, Conversation.id == Message.conversation_id)
        .join(Reporter, Reporter.id == MessageReport.reporter_id)
        .outerjoin(Reviewer, Reviewer.id == MessageReport.reviewed_by_user_id)
        .where(Conversation.organisation_id == admin.organisation_id, MessageReport.created_at >= cutoff)
    )


def _report_view(row) -> ReportView:
    report, message, conversation, reporter, reviewer_username = row
    return ReportView(
        id=report.id,
        message_id=message.id,
        conversation_name=conversation.name or "Direct message",
        reporter_username=reporter.username,
        reason=report.reason,
        message_body=message.body,
        created_at=iso_utc(report.created_at),
        review_status=report.review_status,
        reviewed_by_username=reviewer_username,
        reviewed_at=iso_utc(report.reviewed_at) if report.reviewed_at is not None else None,
    )


def list_reports(
    db: Session,
    admin: User,
    limit: int,
    offset: int = 0,
    review_status: str | None = None,
    *,
    source_ip: str,
) -> ReportList:
    require_security_reviewer(admin)
    cutoff = report_cutoff()
    query = _report_query(admin, cutoff)
    count_query = (
        select(func.count(MessageReport.id))
        .join(Message, Message.id == MessageReport.message_id)
        .join(Conversation, Conversation.id == Message.conversation_id)
        .where(Conversation.organisation_id == admin.organisation_id, MessageReport.created_at >= cutoff)
    )
    if review_status is not None:
        query = query.where(MessageReport.review_status == review_status)
        count_query = count_query.where(MessageReport.review_status == review_status)
    rows = db.execute(
        query.order_by(MessageReport.id.desc()).offset(offset).limit(limit)
    ).all()
    total = db.scalar(count_query) or 0
    reports = [_report_view(row) for row in rows]
    if reports:
        record_report_access(
            db, organisation_id=admin.organisation_id, actor_user_id=admin.id,
            source_ip=source_ip, report_ids=[report.id for report in reports],
        )
        db.commit()
    return ReportList(
        reports=reports,
        total=total,
        offset=offset,
        limit=limit,
    )


def list_audit_events(
    db: Session,
    admin: User,
    limit: int,
    offset: int = 0,
    event_type: str | None = None,
    *,
    outcome: Outcome | None = None,
    source_ip: str = "unknown",
) -> AuditEventList:
    require_security_reviewer(admin)
    cutoff = audit_cutoff()
    query = select(AuditEvent, User.username).outerjoin(
        User, User.id == AuditEvent.actor_user_id
    ).where(AuditEvent.organisation_id == admin.organisation_id, AuditEvent.occurred_at >= cutoff)
    count_query = select(func.count(AuditEvent.id)).where(
        AuditEvent.organisation_id == admin.organisation_id, AuditEvent.occurred_at >= cutoff
    )
    if event_type is not None:
        query = query.where(AuditEvent.event_type == event_type)
        count_query = count_query.where(AuditEvent.event_type == event_type)
    if outcome is not None:
        query = query.where(AuditEvent.outcome == outcome)
        count_query = count_query.where(AuditEvent.outcome == outcome)
    rows = db.execute(
        query.order_by(AuditEvent.id.desc()).offset(offset).limit(limit)
    ).all()
    total = db.scalar(count_query) or 0
    record_platform_event(
        "audit_log_accessed", "success", organisation_id=admin.organisation_id,
        actor_user_id=admin.id, source_ip=source_ip, results=len(rows), offset=offset,
    )
    return AuditEventList(
        events=[
            AuditEventView(
                id=event.id,
                event_type=event.event_type,
                actor_username=username,
                timestamp=iso_utc(event.occurred_at),
                source_ip=event.source_ip,
                details=event.details,
                outcome=event.outcome,
                reason_code=event.reason_code,
                request_id=event.request_id,
                target_type=event.target_type,
                target_id=event.target_id,
            )
            for event, username in rows
        ],
        total=total,
        offset=offset,
        limit=limit,
    )


def update_report_status(
    db: Session,
    admin: User,
    report_id: int,
    review_status: str,
    source_ip: str,
) -> ReportView:
    require_security_reviewer(admin)
    row = db.execute(_report_query(admin, report_cutoff()).where(MessageReport.id == report_id)).first()
    if row is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Report not found.")
    report = row[0]
    report.review_status = review_status
    report.reviewed_by_user_id = admin.id
    report.reviewed_at = int(time.time())
    record_event(
        db,
        event_type="message_report_reviewed",
        organisation_id=admin.organisation_id,
        actor_user_id=admin.id,
        source_ip=source_ip,
        details=f"Report {report.id} status changed to {review_status}.",
        target_type="report", target_id=report.id,
    )
    record_report_access(
        db, organisation_id=admin.organisation_id, actor_user_id=admin.id,
        source_ip=source_ip, report_ids=[report_id],
    )
    response = _report_view((*row[:4], admin.username))
    db.commit()
    return response


EMAIL_PATTERN = re.compile(r"[A-Za-z0-9._%+-]+@([A-Za-z0-9-]+(?:\.[A-Za-z0-9-]+)+)")


def _conversation_name(db: Session, conversation: Conversation, viewer: User) -> str:
    if conversation.kind == "group":
        return conversation.name or "Group"
    other = db.scalar(
        select(User)
        .join(ConversationMember, ConversationMember.user_id == User.id)
        .where(ConversationMember.conversation_id == conversation.id, User.id != viewer.id)
    )
    return other.display_name if other is not None else "Direct message"


def _message_in_reach(db: Session, user: User, message_id: int) -> tuple[Message, User]:
    """Returns the message and its author when the user may see it; otherwise 404."""
    row = db.execute(
        select(Message, User)
        .join(User, User.id == Message.sender_id)
        .where(Message.id == message_id)
    ).first()
    if row is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Message not found.")
    message, author = row
    require_conversation_member(db, user, message.conversation_id)
    return message, author


def _detected_domain(body: str) -> str | None:
    match = EMAIL_PATTERN.search(body)
    return match.group(1).lower() if match is not None else None


def get_reportable(db: Session, user: User, message_id: int) -> ReportableView:
    message, author = _message_in_reach(db, user, message_id)
    conversation = db.get(Conversation, message.conversation_id)
    if conversation is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Message not found.")
    return ReportableView(
        id=message.id,
        conversation_name=_conversation_name(db, conversation, user),
        author_name=author.display_name,
        body=message.body,
        created_at=iso_utc(message.created_at),
        detected_domain=_detected_domain(message.body),
    )


def submit_report(
    db: Session,
    user: User,
    message_id: int,
    reason: str,
    source_ip: str,
) -> None:
    message, _ = _message_in_reach(db, user, message_id)
    db.add(
        MessageReport(
            message_id=message.id,
            reporter_id=user.id,
            reason=reason,
            created_at=int(time.time()),
        )
    )
    # The audit row records the event, never the reported text.
    record_event(
        db,
        event_type="message_reported",
        organisation_id=user.organisation_id,
        actor_user_id=user.id,
        source_ip=source_ip,
        details=f"Message {message.id} reported.",
        target_type="message", target_id=message.id,
    )
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="You have already reported this message.",
        ) from None
