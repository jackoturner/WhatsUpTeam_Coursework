from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

from app.identity import AccountEmail

RoleValue = Literal["employee", "group_manager", "org_admin"]


class ManagedUserView(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    username: str
    email: str | None
    display_name: str
    role: RoleValue
    is_active: bool


class ManagedUserList(BaseModel):
    users: list[ManagedUserView]


class CreateUserRequest(BaseModel):
    email: AccountEmail
    display_name: str = Field(min_length=1, max_length=100)
    password: str = Field(min_length=12, max_length=128)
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


class OrganisationUpdateRequest(BaseModel):
    name: str = Field(min_length=1, max_length=100)

    @field_validator("name")
    @classmethod
    def check_name(cls, value: str) -> str:
        stripped = value.strip()
        if not stripped:
            raise ValueError("Organisation name must not be blank.")
        return stripped
