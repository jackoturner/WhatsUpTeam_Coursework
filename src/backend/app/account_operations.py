"""Tools for trusted deployment operators using the application database."""

import argparse
import json
import logging
import time

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.database import get_engine
from app.identity import normalise_email
from app.models.organisation_application import OrganisationApplication
from app.models.user import User
from app.roles import PRIVILEGED_ROLES
from app.services import account_links, account_mail, organisation_registration
from app.services.audit import record_event, record_platform_event


def list_applications(db: Session) -> list[dict]:
    applications = db.scalars(select(OrganisationApplication).where(
        OrganisationApplication.status.in_({"review_pending", "approved"}),
        OrganisationApplication.expires_at > int(time.time()),
    ).order_by(OrganisationApplication.id))
    return [
        {
            "id": application.id, "status": application.status, "name": application.organisation_name,
            "work_email": application.email, "registered_address": application.business_address,
            "registry": application.registry_jurisdiction, "registration_number": application.registry_number,
        }
        for application in applications
    ]


def reject_application(db: Session, application_id: int) -> None:
    application = db.get(OrganisationApplication, application_id, with_for_update=True)
    if application is None or application.status not in {"review_pending", "approved"}:
        raise ValueError("This application is unavailable for review.")
    application.status = "rejected"
    application.expires_at = int(time.time()) + 7 * organisation_registration.DAY
    application.token_hash = None
    application.token_expires_at = None
    application.verified_business_key = None
    db.commit()
    record_platform_event("organisation_application_rejected", "success", target_id=application_id)


def authorise_privileged_recovery(
    db: Session, address: str, identity_reference: str, reviewer_reference: str
) -> tuple[str, str]:
    references = identity_reference.strip(), reviewer_reference.strip()
    if any(not reference or len(reference) > 75 for reference in references) or references[0] == references[1]:
        raise ValueError("Provide two distinct, nonempty verification references of at most 75 characters.")
    user = db.scalar(select(User).where(
        User.email == normalise_email(address),
        User.role.in_(PRIVILEGED_ROLES), User.is_active.is_(True), User.is_invited.is_(False),
    ).with_for_update())
    if user is None or not user.email:
        raise ValueError("Eligible privileged account not found.")
    email = user.email
    token = account_links.issue_link(db, user, "owner_reset")
    record_event(
        db, event_type="privileged_recovery_authorised", organisation_id=user.organisation_id,
        actor_user_id=None, source_ip="127.0.0.1",
        details=f"User {user.id}. Identity check {references[0]}. Independent approval {references[1]}.",
        target_type="user", target_id=user.id,
    )
    db.commit()
    return email, token


def main() -> None:
    logging.basicConfig(level=logging.INFO)
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("list-applications")
    approve = commands.add_parser("approve-application")
    approve.add_argument("id", type=int)
    approve.add_argument("--registry-reference", required=True)
    approve.add_argument("--authority-reference", required=True)
    reject = commands.add_parser("reject-application")
    reject.add_argument("id", type=int)
    recover = commands.add_parser("recover-privileged")
    recover.add_argument("email")
    recover.add_argument("--identity-reference", required=True)
    recover.add_argument("--reviewer-reference", required=True)
    args = parser.parse_args()
    with Session(get_engine()) as db:
        if args.command == "list-applications":
            print(json.dumps(list_applications(db), indent=2))
            return
        if args.command == "reject-application":
            reject_application(db, args.id)
            print("Application rejected.")
            return
        account_mail.require_mail_configuration()
        if args.command == "approve-application":
            email, token = organisation_registration.approve(db, args.id, args.registry_reference, args.authority_reference)
            record_platform_event("organisation_application_approved", "success", target_id=args.id)
            purpose = "activate_org"
        else:
            email, token = authorise_privileged_recovery(db, args.email, args.identity_reference, args.reviewer_reference)
            purpose = "owner_reset"
        if not account_mail.send_account_link(email, token, purpose):
            raise SystemExit("Approval saved. Email delivery failed. Check the relay and retry.")
        print("Account link sent to the registered work address.")


if __name__ == "__main__":
    main()
