from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator


class RegisterRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    email: str = Field(min_length=3, max_length=254)
    password: str = Field(min_length=12, max_length=256)
    account_type: Literal["individual", "business"]
    organization_name: str | None = Field(default=None, max_length=160)

    @field_validator("email")
    @classmethod
    def normalize_email(cls, value: str) -> str:
        value = value.strip().lower()
        if "@" not in value or "." not in value.rsplit("@", 1)[-1]:
            raise ValueError("Email address is invalid")
        return value

    @field_validator("organization_name")
    @classmethod
    def normalize_organization_name(cls, value: str | None) -> str | None:
        return value.strip() or None if value is not None else None

    @model_validator(mode="after")
    def business_requires_name(self):
        if self.account_type == "business" and not self.organization_name:
            raise ValueError("Business accounts require an organization name")
        if self.account_type == "individual" and self.organization_name:
            raise ValueError("Individual accounts cannot set an organization name")
        return self


class LoginRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    email: str = Field(min_length=3, max_length=254)
    password: str = Field(min_length=1, max_length=256)


class ChallengeRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    token: str = Field(min_length=32, max_length=128)


class PasswordResetRequest(ChallengeRequest):
    new_password: str = Field(min_length=12, max_length=256)


class ForgotPasswordRequest(BaseModel):
    email: str = Field(min_length=3, max_length=254)


class AccountRead(BaseModel):
    id: int
    email: str
    account_type: Literal["individual", "business"]
    organization_id: int | None
    organization_name: str | None
    organization_role: Literal["owner", "admin", "member"] | None = None
    email_verified: bool


class AuthMessage(BaseModel):
    message: str
    email_delivery_configured: bool | None = None
