from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator

from app.models.user import User
from app.identity import AccountEmail
from app.roles import RoleValue


class LoginRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    email: str = Field(min_length=1, max_length=254)
    password: str = Field(min_length=1, max_length=128, repr=False)


class LoginChallengeView(BaseModel):
    mfa_required: Literal[True] = True


class LoginMfaRequest(BaseModel):
    code: str = Field(pattern=r"^[0-9]{6}$", repr=False)


class AccountLinkRequest(BaseModel):
    token: str = Field(min_length=32, max_length=128, repr=False)
    password: str = Field(min_length=12, max_length=128, repr=False)


class MfaSetupRequest(BaseModel):
    password: str = Field(min_length=1, max_length=128, repr=False)


class MfaConfirmRequest(BaseModel):
    code: str = Field(pattern=r"^[0-9]{6}$", repr=False)


class RegisterOrganisationRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    organisation_name: str = Field(min_length=1, max_length=100)
    email: AccountEmail
    business_address: str = Field(min_length=1, max_length=255)
    registry_jurisdiction: str = Field(min_length=1, max_length=100)
    registry_number: str = Field(min_length=1, max_length=80)

    @field_validator("organisation_name", "business_address", "registry_jurisdiction", "registry_number")
    @classmethod
    def check_name(cls, value: str) -> str:
        stripped = value.strip()
        if not stripped:
            raise ValueError("Name must not be blank.")
        return stripped


class VerifyOrganisationRequest(BaseModel):
    token: str = Field(min_length=32, max_length=128, repr=False)


class ActivateOrganisationRequest(VerifyOrganisationRequest):
    display_name: str = Field(min_length=1, max_length=100)
    password: str = Field(min_length=12, max_length=128, repr=False)

    @field_validator("display_name")
    @classmethod
    def check_display_name(cls, value: str) -> str:
        if not value.strip():
            raise ValueError("Name must not be blank.")
        return value.strip()


class ProfileUpdateRequest(BaseModel):
    display_name: str = Field(min_length=1, max_length=100)

    @field_validator("display_name")
    @classmethod
    def check_display_name(cls, value: str) -> str:
        stripped = value.strip()
        if not stripped:
            raise ValueError("Display name must not be blank.")
        return stripped


class PasswordChangeRequest(BaseModel):
    current_password: str = Field(min_length=1, max_length=128)
    new_password: str = Field(min_length=12, max_length=128)


class OrganisationView(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    name: str
    require_confidential_attachments: bool = False


class UserView(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    username: str
    email: str | None
    display_name: str
    role: RoleValue
    organisation: OrganisationView
    avatar_url: str | None
    mfa_setup_required: bool = False


def user_view(user: User, *, mfa_setup_required: bool = False) -> UserView:
    return UserView.model_validate(user).model_copy(update={"mfa_setup_required": mfa_setup_required})
