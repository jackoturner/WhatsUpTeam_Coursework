import os
import time

import pyotp
from cryptography.fernet import Fernet, InvalidToken
from fastapi import HTTPException
from sqlalchemy import delete
from sqlalchemy.orm import Session

from app.models.account_security import AccountMfa
from app.models.auth_session import AuthSession
from app.models.user import User
from app.services.audit import record_event


def enrolled(db: Session, user_id: int) -> bool:
    factor = db.get(AccountMfa, user_id)
    return factor is not None and factor.pending_session is None


def reset_enrolment(db: Session, user: User) -> bool:
    factor = db.get(AccountMfa, user.id, with_for_update=True)
    if factor is None:
        return False
    db.delete(factor)
    return True


def _cipher() -> Fernet:
    try:
        return Fernet(os.environ["MFA_ENCRYPTION_KEY"].encode("ascii"))
    except (KeyError, ValueError):
        raise HTTPException(status_code=503, detail="Authenticator setup is not configured.") from None


def _secret(factor: AccountMfa) -> str:
    try:
        return _cipher().decrypt(factor.encrypted_secret.encode("ascii")).decode("ascii")
    except InvalidToken:
        raise HTTPException(status_code=503, detail="Authenticator verification is unavailable.") from None


def _accept_code(factor: AccountMfa, code: str) -> None:
    totp = pyotp.TOTP(_secret(factor))
    current = int(time.time()) // totp.interval
    for step in (current, current - 1, current + 1):
        if (factor.last_step is None or step > factor.last_step) and pyotp.utils.strings_equal(
            totp.at(step * totp.interval), code
        ):
            factor.last_step = step
            return
    raise HTTPException(status_code=401, detail="Invalid or already used authenticator code.")


def _enrolled_factor(db: Session, user: User) -> AccountMfa:
    factor = db.get(AccountMfa, user.id, with_for_update=True)
    if factor is None or factor.pending_session is not None:
        raise HTTPException(status_code=401, detail="Authenticator verification is required.")
    return factor


def verify_authenticator(db: Session, user: User, code: str) -> None:
    _accept_code(_enrolled_factor(db, user), code)


def start_setup(db: Session, user: User, session: AuthSession, password: str) -> str:
    from app.services.auth import verify_password

    db.refresh(user, with_for_update=True)
    if not user.is_active or session.mfa_verified or not verify_password(password, user.password_hash):
        raise HTTPException(status_code=403, detail="Authenticator setup is not available.")
    factor = db.get(AccountMfa, user.id, with_for_update=True)
    if factor is not None and factor.pending_session is None:
        raise HTTPException(status_code=409, detail="An authenticator is already enrolled.")
    if factor is not None and factor.pending_session == session.token_hash:
        return _secret(factor)
    secret = pyotp.random_base32()
    if factor is None:
        factor = AccountMfa(user_id=user.id)
        db.add(factor)
    factor.encrypted_secret = _cipher().encrypt(secret.encode("ascii")).decode("ascii")
    factor.pending_session = session.token_hash
    db.commit()
    return secret


def confirm_setup(db: Session, user: User, session: AuthSession, code: str, source_ip: str) -> None:
    db.refresh(user, with_for_update=True)
    db.refresh(session, with_for_update=True)
    if not user.is_active or session.mfa_verified:
        raise HTTPException(status_code=403, detail="Authenticator setup is not available.")
    factor = db.get(AccountMfa, user.id, with_for_update=True)
    if factor is None or factor.pending_session != session.token_hash:
        raise HTTPException(status_code=400, detail="Start authenticator setup first.")
    _accept_code(factor, code)
    factor.pending_session = None
    factor.recovery_hash = None
    db.execute(delete(AuthSession).where(AuthSession.user_id == user.id))
    record_event(
        db, event_type="mfa_enrolled", organisation_id=user.organisation_id,
        actor_user_id=user.id, source_ip=source_ip, details="Authenticator enrolled.",
        target_type="user", target_id=user.id,
    )
