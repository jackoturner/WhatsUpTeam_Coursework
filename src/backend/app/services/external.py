import time

from fastapi import HTTPException
from sqlalchemy import and_, case, func, or_, select
from sqlalchemy.orm import Session, aliased

from app.identity import normalise_email, workspace_domains as domains

from app.models.external import (
    ExternalBlock, ExternalClosure, ExternalMessage, ExternalPolicy, ExternalReport, ExternalThread, ExternalUserBlock,
)
from app.models.organisation import Organisation
from app.models.user import User
from app.services.access import require_org_admin, require_security_reviewer
from app.services.audit import record_event, record_report_access
from app.services.retention import report_cutoff
from app.views.external import ExternalMessageView, ExternalPolicyRequest, ExternalPolicyView, ExternalReportView, ExternalThreadView
from app.views.messaging import iso_utc

def _workspace_address(user: User, domain_map: dict[int, str]) -> str | None:
    domain = domain_map.get(user.organisation_id)
    if domain is not None and user.email is not None and user.email.rsplit("@", 1)[-1] == domain:
        return user.email
    return None


def _missing() -> HTTPException:
    return HTTPException(status_code=404, detail="External contact or conversation unavailable.")


def _participants(db: Session, user: User, thread_id: int, *, lock: bool = False) -> tuple[ExternalThread, User]:
    query = select(ExternalThread).where(
        ExternalThread.id == thread_id,
        or_(ExternalThread.first_user_id == user.id, ExternalThread.second_user_id == user.id),
    )
    thread = db.scalar(query.with_for_update().execution_options(populate_existing=True) if lock else query)
    if thread is None:
        raise _missing()
    peer_id = thread.second_user_id if thread.first_user_id == user.id else thread.first_user_id
    peer = db.get(User, peer_id, populate_existing=lock, with_for_update=lock)
    if peer is None or peer.organisation_id == user.organisation_id:
        raise _missing()
    return thread, peer


def _lock_organisations(db: Session, *organisation_ids: int) -> None:
    db.scalars(
        select(Organisation.id).where(Organisation.id.in_(organisation_ids))
        .order_by(Organisation.id).with_for_update()
    ).all()


def _require_contact_allowed(db: Session, user: User, peer: User, domain_map: dict[int, str]) -> None:
    if not peer.is_active or _workspace_address(user, domain_map) is None or _workspace_address(peer, domain_map) is None:
        raise _missing()
    blocked = db.scalar(select(ExternalBlock).where(or_(
        and_(ExternalBlock.organisation_id == user.organisation_id, ExternalBlock.blocked_organisation_id == peer.organisation_id),
        and_(ExternalBlock.organisation_id == peer.organisation_id, ExternalBlock.blocked_organisation_id == user.organisation_id),
    )).with_for_update())
    if blocked is not None:
        raise HTTPException(status_code=403, detail="Contact between these organisations is blocked.")
    for local, remote in ((user, peer), (peer, user)):
        if db.get(ExternalUserBlock, (local.organisation_id, remote.id), with_for_update=True) is not None:
            raise HTTPException(status_code=403, detail="External contact is blocked.")
        policy = db.get(ExternalPolicy, local.organisation_id, with_for_update=True)
        if policy is None or policy.mode == "disabled" or (
            policy.mode == "trusted" and remote.organisation_id not in policy.trusted_organisation_ids
        ):
            raise HTTPException(status_code=403, detail="External access policy does not allow this contact.")


def _thread_view(
    thread: ExternalThread, user: User, peer: User, domain_map: dict[int, str],
    closure: ExternalClosure | None = None, latest: ExternalMessage | None = None,
    received_id: int | None = None,
) -> ExternalThreadView:
    address = _workspace_address(peer, domain_map)
    incoming = thread.requester_id != user.id
    status = closure.status if closure else thread.status
    disclose_identity = incoming or thread.status == "accepted"
    return ExternalThreadView(
        id=thread.id, contact=peer.display_name if disclose_identity else address or "External contact",
        address=address, status=status, incoming=incoming,
        organisation=peer.organisation.name if disclose_identity else None,
        introduction=thread.introduction,
        last_message=latest.body if latest else None,
        last_message_at=iso_utc(latest.created_at) if latest else None,
        last_message_id=latest.id if latest else None,
        last_received_message_id=received_id,
    )


def inbox(db: Session, user: User) -> tuple[str | None, list[ExternalThreadView]]:
    domain_map = domains()
    threads = db.scalars(select(ExternalThread).where(or_(
        ExternalThread.first_user_id == user.id, ExternalThread.second_user_id == user.id,
    )).order_by(ExternalThread.id.desc())).all()
    peers = db.scalars(select(User).where(User.id.in_({
        thread.second_user_id if thread.first_user_id == user.id else thread.first_user_id
        for thread in threads
    }))).all()
    by_id = {peer.id: peer for peer in peers}
    thread_ids = [thread.id for thread in threads]
    closures = {row.thread_id: row for row in db.scalars(
        select(ExternalClosure).where(ExternalClosure.thread_id.in_(thread_ids))
    )}
    latest_ids = (
        select(
            func.max(ExternalMessage.id).label("message_id"),
            func.max(case((ExternalMessage.sender_id != user.id, ExternalMessage.id))).label("received_id"),
        )
        .where(ExternalMessage.thread_id.in_(thread_ids), ExternalMessage.thread_id.not_in(closures))
        .group_by(ExternalMessage.thread_id)
        .subquery()
    )
    latest = {
        message.thread_id: (message, received_id)
        for message, received_id in db.execute(
            select(ExternalMessage, latest_ids.c.received_id)
            .join(latest_ids, latest_ids.c.message_id == ExternalMessage.id)
        )
    }
    views = []
    for thread in threads:
        peer_id = thread.second_user_id if thread.first_user_id == user.id else thread.first_user_id
        peer = by_id.get(peer_id)
        if peer is not None and peer.organisation_id != user.organisation_id:
            message, received_id = latest.get(thread.id, (None, None))
            views.append(_thread_view(thread, user, peer, domain_map, closures.get(thread.id), message, received_id))
    return (domain_map.get(user.organisation_id) if _workspace_address(user, domain_map) else None), views


def _audit_connection(db: Session, user: User, thread_id: int, action: str, source_ip: str) -> None:
    record_event(
        db, event_type=f"external_contact_{action}", organisation_id=user.organisation_id,
        actor_user_id=user.id, source_ip=source_ip, details=f"External connection {thread_id}: {action}.",
        target_type="external_thread", target_id=thread_id,
    )


def request_contact(
    db: Session, user: User, address: str, source_ip: str, *, introduction: str | None = None,
) -> ExternalThreadView:
    try:
        email = normalise_email(address)
    except ValueError:
        raise HTTPException(status_code=422, detail="Enter the contact's full registered email address.") from None
    domain = email.rsplit("@", 1)[1]
    domain_map = domains()
    target_id = next((org_id for org_id, org_domain in domain_map.items() if org_domain == domain), None)
    if target_id is None or target_id == user.organisation_id or _workspace_address(user, domain_map) is None:
        raise _missing()
    _lock_organisations(db, user.organisation_id, target_id)
    peer = db.scalar(select(User).where(
        User.organisation_id == target_id, User.email == email, User.is_active.is_(True),
    ).with_for_update())
    if peer is None:
        raise _missing()
    _require_contact_allowed(db, user, peer, domain_map)
    first, second = sorted((user.id, peer.id))
    thread = db.scalar(select(ExternalThread).where(
        ExternalThread.first_user_id == first, ExternalThread.second_user_id == second,
    ).with_for_update())
    if thread is None:
        thread = ExternalThread(
            first_user_id=first, second_user_id=second, requester_id=user.id,
            status="pending", introduction=introduction,
        )
        db.add(thread)
        db.flush()
        _audit_connection(db, user, thread.id, "requested", source_ip)
        db.commit()
    return _thread_view(thread, user, peer, domain_map, db.get(ExternalClosure, thread.id))


def decide(db: Session, user: User, thread_id: int, decision: str, source_ip: str) -> ExternalThreadView:
    thread, peer = _participants(db, user, thread_id)
    _lock_organisations(db, user.organisation_id, peer.organisation_id)
    thread, peer = _participants(db, user, thread_id, lock=True)
    domain_map = domains()
    closure = db.get(ExternalClosure, thread.id, with_for_update=True)
    if closure is not None and closure.status == decision:
        return _thread_view(thread, user, peer, domain_map, closure)
    if closure is not None:
        raise HTTPException(status_code=409, detail="This connection is closed.")
    requester = thread.requester_id == user.id
    if (requester and decision in {"accepted", "declined"}) or (not requester and decision == "cancelled"):
        raise HTTPException(status_code=403, detail="This action is unavailable for your role in the request.")
    if decision == thread.status:
        return _thread_view(thread, user, peer, domain_map)
    if (decision == "revoked" and thread.status != "accepted") or (
        decision in {"accepted", "declined", "cancelled"} and thread.status != "pending"
    ):
        raise HTTPException(status_code=409, detail="This action is unavailable for the current connection status.")
    if decision == "accepted":
        _require_contact_allowed(db, user, peer, domain_map)
    if decision in {"cancelled", "revoked"}:
        closure = ExternalClosure(thread_id=thread.id, status=decision)
        db.add(closure)
    else:
        thread.status = decision
    _audit_connection(db, user, thread.id, decision, source_ip)
    db.commit()
    return _thread_view(thread, user, peer, domain_map, closure)


def report_request(db: Session, user: User, thread_id: int, reason: str, source_ip: str) -> ExternalThreadView:
    _, peer = _participants(db, user, thread_id)
    _lock_organisations(db, user.organisation_id, peer.organisation_id)
    thread, peer = _participants(db, user, thread_id, lock=True)
    if thread.requester_id == user.id:
        raise HTTPException(status_code=403, detail="Only the recipient can report this request.")
    if db.scalar(select(ExternalReport.id).where(
        ExternalReport.request_thread_id == thread.id, ExternalReport.reporter_id == user.id,
    ).with_for_update()) is not None:
        return _thread_view(thread, user, peer, domains())
    if thread.status != "pending" or db.get(ExternalClosure, thread.id, with_for_update=True) is not None:
        raise HTTPException(status_code=409, detail="Only pending requests can be reported.")
    thread.status = "declined"
    db.add(ExternalReport(
        request_thread_id=thread.id, reporter_id=user.id, organisation_id=user.organisation_id,
        reason=reason, created_at=int(time.time()),
    ))
    _audit_connection(db, user, thread.id, "reported_and_declined", source_ip)
    db.commit()
    return _thread_view(thread, user, peer, domains())


def _message_view(message: ExternalMessage, user: User) -> ExternalMessageView:
    return ExternalMessageView(
        id=message.id, body=message.body, created_at=iso_utc(message.created_at), is_mine=message.sender_id == user.id,
    )


def messages(db: Session, user: User, thread_id: int, before_id: int | None) -> list[ExternalMessageView]:
    thread, _ = _participants(db, user, thread_id)
    _require_open_thread(db, thread)
    query = select(ExternalMessage).where(ExternalMessage.thread_id == thread.id)
    if before_id is not None:
        query = query.where(ExternalMessage.id < before_id)
    rows = db.scalars(query.order_by(ExternalMessage.id.desc()).limit(50)).all()
    return [_message_view(message, user) for message in reversed(rows)]


def send(db: Session, user: User, thread_id: int, body: str) -> ExternalMessageView:
    _, peer = _participants(db, user, thread_id)
    _lock_organisations(db, user.organisation_id, peer.organisation_id)
    thread, peer = _participants(db, user, thread_id, lock=True)
    _require_open_thread(db, thread, lock=True)
    _require_contact_allowed(db, user, peer, domains())
    message = ExternalMessage(thread_id=thread.id, sender_id=user.id, body=body, created_at=int(time.time()))
    db.add(message)
    db.commit()
    return _message_view(message, user)


def _require_open_thread(db: Session, thread: ExternalThread, *, lock: bool = False) -> None:
    if thread.status != "accepted" or db.get(ExternalClosure, thread.id, with_for_update=lock) is not None:
        raise HTTPException(status_code=403, detail="This external conversation is unavailable.")


def report(db: Session, user: User, thread_id: int, message_id: int, reason: str, source_ip: str) -> None:
    _, peer = _participants(db, user, thread_id)
    _lock_organisations(db, user.organisation_id, peer.organisation_id)
    thread, peer = _participants(db, user, thread_id, lock=True)
    _require_open_thread(db, thread, lock=True)
    message = db.scalar(select(ExternalMessage).where(
        ExternalMessage.id == message_id, ExternalMessage.thread_id == thread.id, ExternalMessage.sender_id == peer.id,
    ))
    if thread.status != "accepted" or message is None:
        raise _missing()
    if db.scalar(select(ExternalReport.id).where(
        ExternalReport.message_id == message.id, ExternalReport.reporter_id == user.id,
    ).with_for_update()) is not None:
        return
    db.add(ExternalReport(
        message_id=message.id, reporter_id=user.id, organisation_id=user.organisation_id,
        reason=reason, created_at=int(time.time()),
    ))
    record_event(db, event_type="external_message_reported", organisation_id=user.organisation_id,
                 actor_user_id=user.id, source_ip=source_ip, details=f"External message {message.id} reported.")
    db.commit()


def _report_evidence(organisation_id: int):
    reporter = aliased(User)
    return (
        select(
            ExternalReport, User, func.coalesce(ExternalMessage.body, ExternalThread.introduction),
            func.coalesce(reporter.email, reporter.display_name),
        )
        .select_from(ExternalReport)
        .outerjoin(ExternalMessage, ExternalReport.message_id == ExternalMessage.id)
        .join(ExternalThread, ExternalThread.id == func.coalesce(ExternalMessage.thread_id, ExternalReport.request_thread_id))
        .join(User, User.id == func.coalesce(ExternalMessage.sender_id, ExternalThread.requester_id))
        .join(reporter, reporter.id == ExternalReport.reporter_id)
        .where(
            ExternalReport.organisation_id == organisation_id, User.organisation_id != organisation_id,
            ExternalReport.created_at >= report_cutoff(),
        )
    )


def reports(db: Session, user: User, before_id: int | None, source_ip: str) -> list[ExternalReportView]:
    require_security_reviewer(user)
    query = _report_evidence(user.organisation_id)
    if before_id is not None:
        query = query.where(ExternalReport.id < before_id)
    rows = db.execute(query.order_by(ExternalReport.id.desc()).limit(50)).all()
    blocked = set(db.scalars(select(ExternalBlock.blocked_organisation_id)
                             .where(ExternalBlock.organisation_id == user.organisation_id)))
    blocked_users = set(db.scalars(select(ExternalUserBlock.blocked_user_id)
                                   .where(ExternalUserBlock.organisation_id == user.organisation_id)))
    domain_map = domains()
    response = [
        ExternalReportView(
            id=report.id, kind="request" if report.request_thread_id is not None else "message",
            domain=domain_map.get(sender.organisation_id), sender=_workspace_address(sender, domain_map) or sender.display_name,
            reporter=reporter_username, reason=report.reason, body=body, blocked=sender.organisation_id in blocked,
            user_blocked=sender.id in blocked_users,
        )
        for report, sender, body, reporter_username in rows
    ]
    if response:
        record_report_access(
            db, organisation_id=user.organisation_id, actor_user_id=user.id, source_ip=source_ip,
            report_ids=[report.id for report in response], external=True,
        )
        db.commit()
    return response


def block_reported_contact(db: Session, user: User, report_id: int, source_ip: str, *, whole_domain: bool) -> None:
    if whole_domain:
        require_org_admin(user)
    else:
        require_security_reviewer(user)
    evidence = db.execute(_report_evidence(user.organisation_id).where(ExternalReport.id == report_id)).one_or_none()
    if evidence is None:
        raise _missing()
    _, sender, _, _ = evidence
    _lock_organisations(db, user.organisation_id, sender.organisation_id)
    if whole_domain:
        if db.get(ExternalBlock, (user.organisation_id, sender.organisation_id), with_for_update=True) is not None:
            return
        db.add(ExternalBlock(organisation_id=user.organisation_id, blocked_organisation_id=sender.organisation_id))
        event_type = "external_domain_blocked"
        target = f"organisation {sender.organisation_id}"
    else:
        if db.get(ExternalUserBlock, (user.organisation_id, sender.id), with_for_update=True) is not None:
            return
        db.add(ExternalUserBlock(organisation_id=user.organisation_id, blocked_user_id=sender.id))
        event_type = "external_user_blocked"
        target = f"user {sender.id}"
    record_event(
        db, event_type=event_type, organisation_id=user.organisation_id,
        actor_user_id=user.id, source_ip=source_ip, details=f"Blocked {target} after external report {report_id}.",
        target_type="organisation" if whole_domain else "user",
        target_id=sender.organisation_id if whole_domain else sender.id,
    )
    db.commit()


def get_policy(db: Session, user: User) -> ExternalPolicyView:
    require_org_admin(user)
    domain_map = domains()
    saved = db.get(ExternalPolicy, user.organisation_id)
    return ExternalPolicyView(
        mode=saved.mode if saved else "disabled",
        trusted_domains=sorted(domain_map[item] for item in saved.trusted_organisation_ids if item in domain_map) if saved else [],
        registered_domains=sorted(domain for org_id, domain in domain_map.items() if org_id != user.organisation_id),
    )


def set_policy(db: Session, user: User, payload: ExternalPolicyRequest, source_ip: str) -> ExternalPolicyView:
    require_org_admin(user)
    by_domain = {domain: org_id for org_id, domain in domains().items() if org_id != user.organisation_id}
    if any(domain not in by_domain for domain in payload.trusted_domains):
        raise HTTPException(status_code=422, detail="Select registered external domains.")
    trusted = sorted({by_domain[domain] for domain in payload.trusted_domains})
    _lock_organisations(db, user.organisation_id)
    saved = db.get(ExternalPolicy, user.organisation_id, with_for_update=True)
    previous_mode = saved.mode if saved else "disabled"
    previous_count = len(saved.trusted_organisation_ids) if saved else 0
    if saved is None:
        saved = ExternalPolicy(organisation_id=user.organisation_id, mode=payload.mode, trusted_organisation_ids=trusted)
        db.add(saved)
    elif (saved.mode, saved.trusted_organisation_ids) == (payload.mode, trusted):
        return get_policy(db, user)
    else:
        saved.mode = payload.mode
        saved.trusted_organisation_ids = trusted
    record_event(
        db, event_type="external_policy_updated", organisation_id=user.organisation_id, actor_user_id=user.id,
        source_ip=source_ip, details=(
            f"External policy mode {previous_mode} to {payload.mode}; "
            f"trusted organisation count {previous_count} to {len(trusted)}."
        ),
        target_type="organisation", target_id=user.organisation_id,
    )
    db.commit()
    return get_policy(db, user)
