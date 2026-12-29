"""Schemas for message reporting and organisation-admin report/audit views."""

from typing import Literal

from pydantic import BaseModel, Field, field_validator

from app.views.messaging import require_non_blank

REPORT_REASON_MAX_LENGTH = 500


class ReportableView(BaseModel):
    id: int
    conversation_name: str
    author_name: str
    body: str
    created_at: str
    detected_domain: str | None


class ReportRequest(BaseModel):
    reason: str = Field(min_length=1, max_length=REPORT_REASON_MAX_LENGTH)

    @field_validator("reason")
    @classmethod
    def check_reason(cls, value: str) -> str:
        return require_non_blank(value)


class ReportView(BaseModel):
    id: int
    message_id: int
    conversation_name: str
    reporter_username: str
    reason: str
    message_body: str
    created_at: str
    review_status: Literal["open", "in_review", "resolved"]
    reviewed_by_username: str | None
    reviewed_at: str | None


class ReportList(BaseModel):
    reports: list[ReportView]
    total: int
    offset: int
    limit: int


class ReportStatusRequest(BaseModel):
    review_status: Literal["open", "in_review", "resolved"]


class AuditEventView(BaseModel):
    id: int
    event_type: str
    actor_username: str | None
    timestamp: str
    source_ip: str
    details: str
    outcome: str
    reason_code: str | None
    request_id: str | None
    target_type: str | None
    target_id: int | None


class AuditEventList(BaseModel):
    events: list[AuditEventView]
    total: int
    offset: int
    limit: int
