"""Message-reporting endpoints, split out of the messaging controller."""

from typing import Annotated

from fastapi import APIRouter, Depends, Request, status
from sqlalchemy.orm import Session

from app.database import get_db
from app.services import reporting
from app.services.access import client_ip
from app.services.auth import current_user, verify_csrf
from app.views.reporting import ReportableView, ReportRequest

router = APIRouter(tags=["reporting"])


@router.get("/messages/{message_id}", response_model=ReportableView)
def get_message(
    message_id: int,
    request: Request,
    db: Annotated[Session, Depends(get_db)],
) -> ReportableView:
    user = current_user(db, request)
    return reporting.get_reportable(db, user, message_id)


@router.post(
    "/messages/{message_id}/reports",
    status_code=status.HTTP_204_NO_CONTENT,
    dependencies=[Depends(verify_csrf)],
)
def report_message(
    message_id: int,
    payload: ReportRequest,
    request: Request,
    db: Annotated[Session, Depends(get_db)],
) -> None:
    user = current_user(db, request)
    reporting.submit_report(db, user, message_id, payload.reason, client_ip(request))
