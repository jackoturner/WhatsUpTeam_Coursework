from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator

from app.views.messaging import require_non_blank


class ExternalRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    address: str = Field(min_length=3, max_length=254)
    introduction: str | None = Field(default=None, max_length=200)

    @field_validator("introduction")
    @classmethod
    def clean_introduction(cls, value: str | None) -> str | None:
        if value is None:
            return None
        return value.strip() or None


class ExternalDecision(BaseModel):
    decision: Literal["accepted", "declined", "cancelled", "revoked"]


class ExternalPolicyRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    mode: Literal["disabled", "trusted", "registered"]
    trusted_domains: list[str] = Field(default_factory=list, max_length=100)


class ExternalPolicyView(ExternalPolicyRequest):
    registered_domains: list[str]


class ExternalReportRequest(BaseModel):
    reason: str = Field(min_length=1, max_length=500)

    @field_validator("reason")
    @classmethod
    def validate_reason(cls, value: str) -> str:
        return require_non_blank(value)


class ExternalThreadView(BaseModel):
    id: int
    contact: str
    address: str | None
    status: Literal["pending", "accepted", "declined", "cancelled", "revoked", "blocked"]
    incoming: bool
    organisation: str | None = None
    introduction: str | None = None
    last_message: str | None = None
    last_message_at: str | None = None
    last_message_id: int | None = None
    last_received_message_id: int | None = None


class ExternalInbox(BaseModel):
    domain: str | None
    threads: list[ExternalThreadView]


class ExternalMessageView(BaseModel):
    id: int
    body: str
    created_at: str
    is_mine: bool


class ExternalReportView(BaseModel):
    id: int
    kind: Literal["request", "message"]
    domain: str | None
    sender: str
    reporter: str
    reason: str
    body: str | None
    blocked: bool
    user_blocked: bool
