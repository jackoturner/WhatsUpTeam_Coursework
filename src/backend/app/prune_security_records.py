"""Apply retention settings to expired security records."""

import asyncio
import time

from fastapi.concurrency import run_in_threadpool
from sqlalchemy import delete
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from app.database import get_engine
from app.models.account_security import AccountLink
from app.models.audit_event import AuditEvent
from app.models.external import ExternalReport
from app.models.message_report import MessageReport
from app.models.organisation_application import OrganisationApplication
from app.services.audit import record_platform_event
from app.services.retention import audit_cutoff, report_cutoff


def prune(db: Session) -> dict[str, int]:
    reports_before = report_cutoff()
    return {
        "internal_reports": db.execute(delete(MessageReport).where(MessageReport.created_at < reports_before)).rowcount,
        "external_reports": db.execute(delete(ExternalReport).where(ExternalReport.created_at < reports_before)).rowcount,
        "audit_events": db.execute(delete(AuditEvent).where(AuditEvent.occurred_at < audit_cutoff())).rowcount,
        "account_links": db.execute(delete(AccountLink).where(AccountLink.expires_at <= int(time.time()))).rowcount,
        "organisation_applications": db.execute(delete(OrganisationApplication).where(
            OrganisationApplication.expires_at <= int(time.time())
        )).rowcount,
    }


def prune_once() -> dict[str, int]:
    try:
        with Session(get_engine()) as session, session.begin():
            counts = prune(session)
    except (SQLAlchemyError, KeyError, ValueError):
        record_platform_event("security_records_purge", "failed", reason_code="retention_job_failed")
        raise
    record_platform_event("security_records_purge", "success", **counts)
    return counts


async def prune_daily() -> None:
    while True:
        try:
            await run_in_threadpool(prune_once)
        except (SQLAlchemyError, KeyError, ValueError):
            # The failed run is logged by prune_once. Try again at the next interval.
            pass
        await asyncio.sleep(86400)


if __name__ == "__main__":
    import logging

    logging.basicConfig(level=logging.INFO)
    print(prune_once())
