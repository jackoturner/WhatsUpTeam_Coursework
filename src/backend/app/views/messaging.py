"""Chat and group request/response schemas.

Reporting and audit schemas live in app.views.reporting. MessageView keeps
its attachments default so file_storage and the files controller can build
message responses without always supplying attachments.
"""

from datetime import UTC, datetime
from typing import Literal

from pydantic import BaseModel, Field, field_validator

from app.views.files import StoredFileView
from app.roles import RoleValue

MESSAGE_MAX_LENGTH = 500


def iso_utc(epoch_seconds: int) -> str:
    return datetime.fromtimestamp(epoch_seconds, tz=UTC).isoformat()


def require_non_blank(value: str) -> str:
    stripped = value.strip()
    if not stripped:
        raise ValueError("Must not be blank.")
    return stripped


class ConversationView(BaseModel):
    id: int
    kind: Literal["direct", "group"]
    name: str
    # Sidebar summary fields; null until the conversation has a message.
    last_message: str | None = None
    last_message_at: str | None = None
    last_message_id: int | None = None
    last_received_message_id: int | None = None
    member_count: int | None = None


class ConversationList(BaseModel):
    conversations: list[ConversationView]


class ContactView(BaseModel):
    id: int
    username: str
    email: str | None
    display_name: str
    role: RoleValue
    avatar_url: str | None


class ContactList(BaseModel):
    contacts: list[ContactView]


class StartDirectRequest(BaseModel):
    contact_id: int = Field(ge=1)


class CreateGroupRequest(BaseModel):
    name: str = Field(min_length=1, max_length=100)
    member_ids: list[int] = Field(default_factory=list, max_length=100)

    @field_validator("name")
    @classmethod
    def check_name(cls, value: str) -> str:
        return require_non_blank(value)

    @field_validator("member_ids")
    @classmethod
    def check_member_ids(cls, value: list[int]) -> list[int]:
        if any(member_id < 1 for member_id in value) or len(value) != len(set(value)):
            raise ValueError("Member ids must be unique positive integers.")
        return value


class GroupNameRequest(BaseModel):
    name: str = Field(min_length=1, max_length=100)

    @field_validator("name")
    @classmethod
    def check_name(cls, value: str) -> str:
        return require_non_blank(value)


class GroupMembersRequest(BaseModel):
    member_ids: list[int] = Field(min_length=1, max_length=100)

    @field_validator("member_ids")
    @classmethod
    def check_member_ids(cls, value: list[int]) -> list[int]:
        if any(member_id < 1 for member_id in value) or len(value) != len(set(value)):
            raise ValueError("Member ids must be unique positive integers.")
        return value


class GroupMemberView(BaseModel):
    user_id: int
    username: str
    display_name: str
    role: RoleValue


class GroupMembershipRequestView(BaseModel):
    id: int
    user_id: int
    username: str
    display_name: str
    requested_by: str
    can_review: bool


class GroupMembershipReviewRequest(BaseModel):
    decision: Literal["approve", "decline"]


class GroupManagerRequest(BaseModel):
    assigned: bool


class GroupView(BaseModel):
    id: int
    name: str
    members: list[GroupMemberView]
    can_manage: bool
    is_member: bool
    membership_requests: list[GroupMembershipRequestView]
    manager_ids: list[int]


class GroupList(BaseModel):
    groups: list[GroupView]


class MessageView(BaseModel):
    id: int
    conversation_id: int
    author_name: str
    body: str
    created_at: str
    is_mine: bool
    attachments: list[StoredFileView] = Field(default_factory=list)


class MessageList(BaseModel):
    messages: list[MessageView]


class SendMessageRequest(BaseModel):
    body: str = Field(min_length=1, max_length=MESSAGE_MAX_LENGTH)

    @field_validator("body")
    @classmethod
    def check_body(cls, value: str) -> str:
        return require_non_blank(value)


class WsIncomingFrame(BaseModel):
    """One client-to-server WebSocket frame: send a message to a conversation."""

    type: Literal["send_message"]
    conversation_id: int = Field(ge=1)
    body: str = Field(min_length=1, max_length=MESSAGE_MAX_LENGTH)

    @field_validator("body")
    @classmethod
    def check_body(cls, value: str) -> str:
        return require_non_blank(value)


class WsOutgoingEvent(BaseModel):
    """One server-to-client WebSocket event.

    Serialise with model_dump(exclude_none=True) so the wire shape is exactly
    {"type": "message.created", "message": {...}} or
    {"type": "error", "detail": "..."}.
    """

    type: Literal["message.created", "error"]
    message: MessageView | None = None
    detail: str | None = None
