import secrets
import time

from fastapi import HTTPException, Response
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.identity import account_handle, email_available_to_workspace
from app.models.organisation import Organisation
from app.models.organisation_application import OrganisationApplication
from app.models.user import User
from app.services import auth
from app.services.audit import record_event
from app.views.auth import ActivateOrganisationRequest, RegisterOrganisationRequest

DAY = 86400


def _issue_token(application: OrganisationApplication, now: int) -> str:
    token = secrets.token_urlsafe(32)
    application.token_hash = auth.token_hash(token)
    application.token_expires_at = now + DAY
    return token


def apply(db: Session, payload: RegisterOrganisationRequest) -> str | None:
    """Accept an application without exposing existing accounts or applications."""
    if not email_available_to_workspace(payload.email, None) or db.scalar(
        select(User.id).where(User.email == payload.email)
    ) is not None:
        return None
    now = int(time.time())
    application = db.scalar(select(OrganisationApplication).where(
        OrganisationApplication.email == payload.email,
    ).with_for_update())
    if application is not None and (application.expires_at is None or application.expires_at > now):
        if (application.status == "email_pending" and application.token_expires_at is not None
                and application.token_expires_at <= now + DAY - 600):
            token = _issue_token(application, now)
            db.commit()
            return token
        return None
    if application is None:
        application = OrganisationApplication(email=payload.email)
        db.add(application)
    application.organisation_name = payload.organisation_name
    application.business_address = payload.business_address
    application.registry_jurisdiction = payload.registry_jurisdiction
    application.registry_number = payload.registry_number
    application.status = "email_pending"
    application.expires_at = now + 2 * DAY
    application.verified_business_key = None
    application.registry_reference = None
    application.authority_reference = None
    token = _issue_token(application, now)
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        return None
    return token


def _lock_token(db: Session, token: str, status: str) -> OrganisationApplication:
    application = db.scalar(select(OrganisationApplication).where(
        OrganisationApplication.token_hash == auth.token_hash(token),
        OrganisationApplication.status == status,
        OrganisationApplication.token_expires_at > int(time.time()),
    ).with_for_update())
    if application is None:
        raise HTTPException(status_code=400, detail="Organisation application link is invalid or expired.")
    return application


def verify_email(db: Session, token: str) -> None:
    application = _lock_token(db, token, "email_pending")
    application.status = "review_pending"
    application.expires_at = int(time.time()) + 14 * DAY
    application.token_hash = None
    application.token_expires_at = None
    db.commit()


def approve(db: Session, application_id: int, registry_reference: str, authority_reference: str) -> tuple[str, str]:
    application = db.get(OrganisationApplication, application_id, with_for_update=True)
    now = int(time.time())
    if (
        application is None or application.status not in {"review_pending", "approved"}
        or application.expires_at is None or application.expires_at <= now
    ):
        raise ValueError("This application is unavailable or has no verified email.")
    references = registry_reference.strip(), authority_reference.strip()
    if any(not reference or len(reference) > 100 for reference in references):
        raise ValueError("Both verification references must contain 1 to 100 characters.")
    registry_key = " ".join(application.registry_jurisdiction.casefold().split())
    registry_number = "".join(c for c in application.registry_number.casefold() if c.isalnum())
    if not registry_number:
        raise ValueError("A valid business registration number is required.")
    application.verified_business_key = auth.token_hash(f"{registry_key}|{registry_number}")
    application.registry_reference, application.authority_reference = references
    application.status = "approved"
    application.expires_at = now + 7 * DAY
    email = application.email
    token = _issue_token(application, now)
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise ValueError("This business already has an approved application or workspace.") from None
    return email, token


def activate(db: Session, payload: ActivateOrganisationRequest, response: Response, source_ip: str) -> User:
    application = _lock_token(db, payload.token, "approved")
    if not email_available_to_workspace(application.email, None):
        raise HTTPException(status_code=409, detail="The email domain is already managed by another workspace.")
    organisation = Organisation(name=application.organisation_name)
    user = User(
        organisation=organisation, username=account_handle(application.email), email=application.email,
        display_name=payload.display_name, password_hash=auth.hash_password(payload.password),
        role="org_admin", is_active=True,
    )
    db.add(user)
    try:
        db.flush()
    except IntegrityError:
        db.rollback()
        raise HTTPException(status_code=409, detail="This workspace could not be created. Contact your platform operator.") from None
    application.organisation_id = organisation.id
    application.status = "activated"
    application.token_hash = None
    application.token_expires_at = None
    application.expires_at = None
    record_event(
        db, event_type="organisation_registered", organisation_id=organisation.id,
        actor_user_id=user.id, source_ip=source_ip,
        details=f"Workspace activated from verified application {application.id}.",
    )
    auth.create_session(db, user, response)
    return user
