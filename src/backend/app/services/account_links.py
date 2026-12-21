import secrets
import time

from fastapi import HTTPException
from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from app.models.account_security import AccountLink
from app.models.auth_session import AuthSession
from app.models.user import User
from app.services import auth, mfa
from app.services.audit import record_event


LINK_LIFETIMES = {
    "invite": 86400, "it_reset": 1800, "owner_reset": 1800, "mfa_login": 300,
}
PASSWORD_LINKS = {"invite", "it_reset", "owner_reset"}


def issue_link(db: Session, user: User, purpose: str) -> str:
    token = secrets.token_urlsafe(32)
    link = db.get(AccountLink, (user.id, purpose), with_for_update=True)
    if link is None:
        link = AccountLink(user_id=user.id, purpose=purpose)
        db.add(link)
    link.token_hash = auth.token_hash(token)
    link.expires_at = int(time.time()) + LINK_LIFETIMES[purpose]
    return token


def lock_link(db: Session, token: str, purposes: set[str]) -> tuple[User, AccountLink]:
    digest = auth.token_hash(token)
    target = db.scalar(select(AccountLink.user_id).where(
        AccountLink.token_hash == digest, AccountLink.purpose.in_(purposes),
    ))
    if target is None:
        raise HTTPException(status_code=400, detail="Account link is invalid or expired.")
    user = db.get(User, target, with_for_update=True)
    link = db.scalar(select(AccountLink).where(
        AccountLink.token_hash == digest, AccountLink.purpose.in_(purposes),
    ).with_for_update())
    if user is None or link is None or link.expires_at <= int(time.time()):
        raise HTTPException(status_code=400, detail="Account link is invalid or expired.")
    return user, link


def complete_link(db: Session, token: str, password: str, source_ip: str) -> None:
    user, link = lock_link(db, token, PASSWORD_LINKS)
    if not auth.account_link_rate_limiter.allow(f"redeem-user:{user.id}"):
        raise HTTPException(status_code=429, detail="Please wait before trying another account link.")
    purpose = link.purpose
    if (
        (purpose == "invite" and not user.is_invited)
        or (purpose != "invite" and (not user.is_active or user.is_invited))
        or (purpose == "it_reset" and user.role != "employee")
        or (purpose == "owner_reset" and user.role == "employee")
    ):
        raise HTTPException(status_code=400, detail="Account link is invalid or expired.")
    if purpose in {"it_reset", "owner_reset"}:
        if mfa.reset_enrolment(db, user):
            record_event(
                db, event_type="mfa_reset", organisation_id=user.organisation_id,
                actor_user_id=user.id, source_ip=source_ip, details="Authenticator reset through account recovery.",
                target_type="user", target_id=user.id, reason_code="account_recovery",
            )
    user.password_hash = auth.hash_password(password)
    if purpose == "invite":
        user.is_active = True
        user.is_invited = False
    record_event(
        db, event_type="invitation_accepted" if purpose == "invite" else "password_reset",
        organisation_id=user.organisation_id, actor_user_id=user.id, source_ip=source_ip,
        details=f"Account link redeemed ({purpose}).",
        target_type="user", target_id=user.id,
    )
    db.execute(delete(AccountLink).where(AccountLink.user_id == user.id))
    revoked = db.execute(delete(AuthSession).where(AuthSession.user_id == user.id)).rowcount
    if revoked:
        record_event(
            db, event_type="sessions_revoked", organisation_id=user.organisation_id,
            actor_user_id=user.id, source_ip=source_ip, details=f"{revoked} sessions revoked by an account link.",
            target_type="user", target_id=user.id, reason_code="account_link_completed",
        )
    db.commit()
