from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Query, Request
from sqlalchemy.orm import Session

from app.database import get_db
from app.services import external
from app.services.access import client_ip
from app.services.auth import LoginRateLimiter, current_user, verify_csrf
from app.views.external import (
    ExternalDecision, ExternalInbox, ExternalMessageView, ExternalPolicyRequest, ExternalPolicyView, ExternalReportRequest,
    ExternalReportView, ExternalRequest, ExternalThreadView,
)
from app.views.messaging import SendMessageRequest

router = APIRouter(prefix="/external", tags=["external messaging"])
Database = Annotated[Session, Depends(get_db)]
Before = Annotated[int | None, Query(ge=1)]
request_limit = LoginRateLimiter()


@router.get("/threads", response_model=ExternalInbox)
def inbox(request: Request, db: Database) -> ExternalInbox:
    domain, threads = external.inbox(db, current_user(db, request))
    return ExternalInbox(domain=domain, threads=threads)


@router.post("/threads", response_model=ExternalThreadView, dependencies=[Depends(verify_csrf)])
def request_contact(payload: ExternalRequest, request: Request, db: Database) -> ExternalThreadView:
    user = current_user(db, request)
    if not request_limit.allow(str(user.id)):
        raise HTTPException(status_code=429, detail="Too many external requests. Try again shortly.")
    return external.request_contact(db, user, payload.address, client_ip(request), introduction=payload.introduction)


@router.patch("/threads/{thread_id}", response_model=ExternalThreadView, dependencies=[Depends(verify_csrf)])
def decide(thread_id: int, payload: ExternalDecision, request: Request, db: Database) -> ExternalThreadView:
    return external.decide(db, current_user(db, request), thread_id, payload.decision, client_ip(request))


@router.post("/threads/{thread_id}/report", response_model=ExternalThreadView, dependencies=[Depends(verify_csrf)])
def report_request(thread_id: int, payload: ExternalReportRequest, request: Request, db: Database) -> ExternalThreadView:
    return external.report_request(db, current_user(db, request), thread_id, payload.reason, client_ip(request))


@router.get("/threads/{thread_id}/messages", response_model=list[ExternalMessageView])
def messages(thread_id: int, request: Request, db: Database, before_id: Before = None) -> list[ExternalMessageView]:
    return external.messages(db, current_user(db, request), thread_id, before_id)


@router.post("/threads/{thread_id}/messages", status_code=201, response_model=ExternalMessageView,
             dependencies=[Depends(verify_csrf)])
def send(thread_id: int, payload: SendMessageRequest, request: Request, db: Database) -> ExternalMessageView:
    return external.send(db, current_user(db, request), thread_id, payload.body)


@router.post("/threads/{thread_id}/messages/{message_id}/report", status_code=204, dependencies=[Depends(verify_csrf)])
def report(thread_id: int, message_id: int, payload: ExternalReportRequest, request: Request, db: Database) -> None:
    external.report(db, current_user(db, request), thread_id, message_id, payload.reason, client_ip(request))


@router.get("/reports", response_model=list[ExternalReportView])
def reports(request: Request, db: Database, before_id: Before = None) -> list[ExternalReportView]:
    return external.reports(db, current_user(db, request), before_id, client_ip(request))


@router.post("/reports/{report_id}/block", status_code=204, dependencies=[Depends(verify_csrf)])
def block_domain(report_id: int, request: Request, db: Database) -> None:
    external.block_reported_contact(db, current_user(db, request), report_id, client_ip(request), whole_domain=True)


@router.post("/reports/{report_id}/block-user", status_code=204, dependencies=[Depends(verify_csrf)])
def block_user(report_id: int, request: Request, db: Database) -> None:
    external.block_reported_contact(db, current_user(db, request), report_id, client_ip(request), whole_domain=False)


@router.get("/policy", response_model=ExternalPolicyView)
def policy(request: Request, db: Database) -> ExternalPolicyView:
    return external.get_policy(db, current_user(db, request))


@router.put("/policy", response_model=ExternalPolicyView, dependencies=[Depends(verify_csrf)])
def update_policy(payload: ExternalPolicyRequest, request: Request, db: Database) -> ExternalPolicyView:
    return external.set_policy(db, current_user(db, request), payload, client_ip(request))
