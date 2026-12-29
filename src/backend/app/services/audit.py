import json
import logging
import time
from contextvars import ContextVar
from dataclasses import dataclass
from typing import Literal

from sqlalchemy.engine import Engine
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session
from starlette.requests import HTTPConnection

from app.models.audit_event import AuditEvent
from app.models.user import User

Outcome = Literal["success", "denied", "failed"]
request_id: ContextVar[str | None] = ContextVar("audit_request_id", default=None)
logger = logging.getLogger("uvicorn.error")


@dataclass(frozen=True)
class AuditActor:
    organisation_id: int
    user_id: int
    engine: Engine


def identify_actor(connection: HTTPConnection, db: Session, user: User) -> None:
    bind = db.get_bind()
    connection.state.audit_actor = AuditActor(
        user.organisation_id, user.id, bind if isinstance(bind, Engine) else bind.engine
    )


def record_platform_event(event_type: str, outcome: Outcome, **metadata: str | int | None) -> None:
    logger.log(
        logging.INFO if outcome == "success" else logging.WARNING,
        "security_audit %s",
        json.dumps({
            "event_type": event_type, "outcome": outcome, "request_id": request_id.get(),
            "occurred_at": int(time.time()), **metadata,
        }),
    )


def record_outcome(
    connection: HTTPConnection,
    *,
    event_type: str,
    outcome: Outcome,
    reason_code: str,
    source_ip: str,
    details: str,
    target_type: str | None = None,
    target_id: int | None = None,
) -> None:
    """Write independently of the action's transaction after its rollback."""
    actor = getattr(connection.state, "audit_actor", None)
    if actor is None:
        record_platform_event(
            event_type, outcome, reason_code=reason_code, source_ip=source_ip,
            target_type=target_type, target_id=target_id, details=details,
        )
        return
    try:
        with Session(actor.engine) as session, session.begin():
            record_event(
                session, event_type=event_type, organisation_id=actor.organisation_id,
                actor_user_id=actor.user_id, source_ip=source_ip, details=details,
                outcome=outcome, reason_code=reason_code, target_type=target_type, target_id=target_id,
            )
    except SQLAlchemyError:
        record_platform_event(
            "audit_write_failed", "failed", original_event=event_type, original_outcome=outcome,
            source_ip=source_ip, reason_code=reason_code, details=details,
            actor_user_id=actor.user_id, organisation_id=actor.organisation_id,
            target_type=target_type, target_id=target_id,
        )


def record_report_access(
    db: Session, *, organisation_id: int, actor_user_id: int, source_ip: str,
    report_ids: list[int], external: bool = False,
) -> None:
    for report_id in report_ids:
        record_event(
            db, event_type="report_evidence_accessed", organisation_id=organisation_id,
            actor_user_id=actor_user_id, source_ip=source_ip,
            details=f"{'External' if external else 'Internal'} report {report_id} evidence viewed.",
            target_type="external_report" if external else "report", target_id=report_id,
        )


def record_event(
    db: Session,
    *,
    event_type: str,
    organisation_id: int,
    actor_user_id: int | None,
    source_ip: str,
    details: str,
    outcome: Outcome = "success",
    reason_code: str | None = None,
    target_type: str | None = None,
    target_id: int | None = None,
) -> None:
    """Adds an audit row to the caller's transaction; the caller commits it with the action."""
    db.add(
        AuditEvent(
            organisation_id=organisation_id,
            event_type=event_type,
            actor_user_id=actor_user_id,
            source_ip=source_ip,
            details=" ".join(details.split())[:255],
            occurred_at=int(time.time()),
            outcome=outcome,
            reason_code=reason_code,
            request_id=request_id.get(),
            target_type=target_type,
            target_id=target_id,
        )
    )
