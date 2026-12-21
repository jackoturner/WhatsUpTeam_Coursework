import secrets

from fastapi import HTTPException, status
from sqlalchemy import delete, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.identity import account_handle, email_available_to_workspace, workspace_domains

from app.models.account_security import AccountLink
from app.models.conversation import GroupManagerAssignment
from app.models.organisation import Organisation
from app.models.auth_session import AuthSession
from app.models.user import User
from app.services import account_links, account_mail
from app.services.access import require_org_admin, require_user_administrator
from app.services.audit import record_event
from app.services.auth import hash_password
from app.views.admin import CreateUserRequest, ManagedUserView, UpdateUserRequest
from app.views.auth import OrganisationView


def list_users(db: Session, admin: User) -> list[ManagedUserView]:
    require_user_administrator(admin)
    query = select(User).where(User.organisation_id == admin.organisation_id)
    if admin.role == "user_admin":
        query = query.where(User.role == "employee")
    users = db.scalars(query.order_by(User.display_name, User.id)).all()
    return [ManagedUserView.model_validate(user) for user in users]


def _require_target_role(admin: User, role: str) -> None:
    require_user_administrator(admin)
    if admin.role == "user_admin" and role != "employee":
        raise HTTPException(status_code=403, detail="User administrators can manage employee accounts only.")


def create_user(
    db: Session,
    admin: User,
    payload: CreateUserRequest,
    source_ip: str,
) -> tuple[ManagedUserView, str]:
    _require_target_role(admin, payload.role)
    account_mail.require_mail_configuration()
    if not email_available_to_workspace(payload.email, admin.organisation_id):
        raise HTTPException(status_code=403, detail="This email domain is managed by another workspace.")
    workspace_domain = workspace_domains().get(admin.organisation_id)
    if workspace_domain and payload.email.rsplit("@", 1)[1] != workspace_domain:
        raise HTTPException(status_code=422, detail="Use an email address in the organisation's work domain.")
    user = User(
        username=account_handle(payload.email),
        email=payload.email,
        display_name=payload.display_name,
        password_hash=hash_password(secrets.token_urlsafe(48)),
        role=payload.role,
        organisation_id=admin.organisation_id,
        avatar_url=None,
        is_active=False,
        is_invited=True,
    )
    db.add(user)
    try:
        db.flush()
    except IntegrityError:
        db.rollback()
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Email is already in use.") from None
    record_event(
        db,
        event_type="user_invited",
        organisation_id=admin.organisation_id,
        actor_user_id=admin.id,
        source_ip=source_ip,
        details=f"User {user.id} invited with role {user.role}.",
    )
    token = account_links.issue_link(db, user, "invite")
    db.commit()
    return ManagedUserView.model_validate(user), token


def resend_invitation(db: Session, admin: User, user_id: int, source_ip: str) -> tuple[str, str]:
    require_user_administrator(admin)
    account_mail.require_mail_configuration()
    user = db.scalar(select(User).where(
        User.id == user_id, User.organisation_id == admin.organisation_id,
    ).with_for_update())
    if user is None:
        raise HTTPException(status_code=404, detail="User not found.")
    _require_target_role(admin, user.role)
    if not user.is_invited or not user.email:
        raise HTTPException(status_code=409, detail="This account has no pending invitation.")
    email = user.email
    token = account_links.issue_link(db, user, "invite")
    record_event(
        db, event_type="invitation_resent", organisation_id=admin.organisation_id,
        actor_user_id=admin.id, source_ip=source_ip, details=f"Invitation renewed for user {user.id}.",
    )
    db.commit()
    return email, token


def issue_employee_recovery(
    db: Session, admin: User, user_id: int, verification_reference: str, source_ip: str
) -> tuple[str, str]:
    require_user_administrator(admin)
    account_mail.require_mail_configuration()
    db.refresh(admin, with_for_update=True)
    require_user_administrator(admin)
    if not admin.is_active:
        raise HTTPException(status_code=403, detail="User administration access required.")
    user = db.scalar(select(User).where(
        User.id == user_id, User.organisation_id == admin.organisation_id, User.role == "employee",
        User.is_active.is_(True), User.is_invited.is_(False),
    ).with_for_update())
    if user is None or not user.email:
        raise HTTPException(status_code=404, detail="Eligible employee account not found.")
    email = user.email
    token = account_links.issue_link(db, user, "it_reset")
    record_event(
        db, event_type="it_recovery_authorised", organisation_id=admin.organisation_id,
        actor_user_id=admin.id, source_ip=source_ip,
        details=f"Recovery authorised for user {user.id}. Verification reference {verification_reference}.",
        target_type="user", target_id=user.id,
    )
    db.commit()
    return email, token


def update_user(
    db: Session,
    admin: User,
    user_id: int,
    payload: UpdateUserRequest,
    source_ip: str,
) -> ManagedUserView:
    require_user_administrator(admin)
    organisation = db.scalar(
        select(Organisation)
        .where(Organisation.id == admin.organisation_id)
        .with_for_update()
    )
    if organisation is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Organisation not found.")
    db.refresh(admin, with_for_update=True)
    require_user_administrator(admin)
    if not admin.is_active:
        raise HTTPException(status_code=403, detail="User administration access required.")
    user = db.scalar(
        select(User).where(
            User.id == user_id,
            User.organisation_id == admin.organisation_id,
        ).with_for_update().execution_options(populate_existing=True)
    )
    if user is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="User not found.")
    _require_target_role(admin, user.role)
    if payload.role is not None and payload.role != user.role:
        require_org_admin(admin)

    if payload.email is not None:
        require_org_admin(admin)
        if user.email is not None and user.email != payload.email:
            raise HTTPException(status_code=409, detail="This account already has a sign-in email.")
        if not email_available_to_workspace(payload.email, admin.organisation_id):
            raise HTTPException(status_code=403, detail="This email domain is managed by another workspace.")

    next_role = payload.role if payload.role is not None else user.role
    next_active = payload.is_active if payload.is_active is not None else user.is_active
    if user.is_invited and next_active:
        raise HTTPException(status_code=409, detail="The employee must accept their invitation to activate the account.")
    is_losing_last_admin = (
        user.role == "org_admin"
        and user.is_active
        and (next_role != "org_admin" or not next_active)
    )
    if is_losing_last_admin:
        other_admin = db.scalar(
            select(User.id).where(
                User.organisation_id == admin.organisation_id,
                User.role == "org_admin",
                User.is_active.is_(True),
                User.id != user.id,
            ).limit(1).with_for_update()
        )
        if other_admin is None:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="The organisation must retain an active administrator.",
            )

    previous_role, previous_active, previous_invited = user.role, user.is_active, user.is_invited
    user.role = next_role
    user.is_active = next_active
    if payload.email is not None:
        user.email = payload.email
    if payload.is_active is False:
        user.is_invited = False
        db.execute(delete(AccountLink).where(AccountLink.user_id == user.id))
    if not next_active or previous_role != next_role:
        revoked = db.execute(delete(AuthSession).where(AuthSession.user_id == user.id)).rowcount
        if revoked:
            record_event(
                db, event_type="sessions_revoked", organisation_id=admin.organisation_id,
                actor_user_id=admin.id, source_ip=source_ip, details=f"{revoked} sessions revoked by an account update.",
                target_type="user", target_id=user.id, reason_code="account_status_or_role_changed",
            )
    if not next_active or next_role != "group_manager":
        db.execute(delete(GroupManagerAssignment).where(GroupManagerAssignment.user_id == user.id))
    record_event(
        db,
        event_type="user_updated",
        organisation_id=admin.organisation_id,
        actor_user_id=admin.id,
        source_ip=source_ip,
        details=(
            f"User {user.id}: role {previous_role} to {next_role}; "
            f"active {previous_active} to {next_active}; invited {previous_invited} to {user.is_invited}."
        ),
        target_type="user", target_id=user.id,
    )
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(status_code=409, detail="Email is already in use.") from None
    db.refresh(user)
    return ManagedUserView.model_validate(user)


def update_organisation_settings(
    db: Session,
    admin: User,
    name: str | None,
    source_ip: str,
    require_confidential_attachments: bool | None = None,
) -> OrganisationView:
    require_org_admin(admin)
    organisation = db.get(Organisation, admin.organisation_id, with_for_update=True)
    if organisation is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Organisation not found.")
    db.refresh(admin, with_for_update=True)
    require_org_admin(admin)
    if not admin.is_active:
        raise HTTPException(status_code=403, detail="Administrator access required.")
    if name is not None and organisation.name != name:
        organisation.name = name
        record_event(
            db, event_type="organisation_updated", organisation_id=organisation.id,
            actor_user_id=admin.id, source_ip=source_ip, details="Organisation name updated.",
            target_type="organisation", target_id=organisation.id,
        )
    previous = organisation.require_confidential_attachments
    if require_confidential_attachments is not None and previous != require_confidential_attachments:
        organisation.require_confidential_attachments = require_confidential_attachments
        record_event(
            db, event_type="attachment_policy_updated", organisation_id=organisation.id,
            actor_user_id=admin.id, source_ip=source_ip,
            details=f"Required confidentiality for new uploads and reshares: {previous} to {require_confidential_attachments}.",
            target_type="organisation", target_id=organisation.id, reason_code="organisation_policy_changed",
        )
    db.commit()
    db.refresh(organisation)
    return OrganisationView.model_validate(organisation)
