from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

from app.identity import AccountEmail
from app.roles import RoleValue


class ManagedUserView(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    username: str
    email: str | None
    display_name: str
    role: RoleValue
    is_active: bool
    is_invited: bool


class ManagedUserList(BaseModel):
    users: list[ManagedUserView]


class CreateUserRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    email: AccountEmail
    display_name: str = Field(min_length=1, max_length=100)
    role: RoleValue = "employee"

    @field_validator("display_name")
    @classmethod
    def check_display_name(cls, value: str) -> str:
        stripped = value.strip()
        if not stripped:
            raise ValueError("Display name must not be blank.")
        return stripped


class UpdateUserRequest(BaseModel):
    role: RoleValue | None = None
    is_active: bool | None = None
    email: AccountEmail | None = None

    @model_validator(mode="after")
    def require_a_change(self):
        if self.role is None and self.is_active is None and self.email is None:
            raise ValueError("Provide an email, role or account status change.")
        return self


class EmployeeRecoveryRequest(BaseModel):
    verification_reference: str = Field(min_length=1, max_length=100)

    @field_validator("verification_reference")
    @classmethod
    def check_reference(cls, value: str) -> str:
        if not value.strip():
            raise ValueError("An identity verification reference is required.")
        return value.strip()


class OrganisationUpdateRequest(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=100)
    require_confidential_attachments: bool | None = None

    @field_validator("name")
    @classmethod
    def check_name(cls, value: str | None) -> str | None:
        if value is None:
            return None
        stripped = value.strip()
        if not stripped:
            raise ValueError("Organisation name must not be blank.")
        return stripped

    @model_validator(mode="after")
    def require_a_change(self):
        if self.name is None and self.require_confidential_attachments is None:
            raise ValueError("Provide an organisation name or attachment policy.")
        return self
