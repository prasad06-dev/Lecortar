from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator

OrganizationRole = Literal["owner", "admin", "member"]
InvitableRole = Literal["admin", "member"]


class OrganizationInvitationCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")
    email: str = Field(min_length=3, max_length=254)
    role: InvitableRole = "member"

    @field_validator("email")
    @classmethod
    def normalize_email(cls, value: str) -> str:
        normalized = value.strip().lower()
        if "@" not in normalized or "." not in normalized.rsplit("@", 1)[-1]:
            raise ValueError("Email address is invalid")
        return normalized


class OrganizationInvitationAction(BaseModel):
    model_config = ConfigDict(extra="forbid")
    token: str = Field(min_length=32, max_length=128)


class OrganizationRoleUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid")
    role: InvitableRole


class OrganizationMemberRead(BaseModel):
    user_id: int
    email: str
    role: OrganizationRole
    joined_at: datetime


class OrganizationInvitationRead(BaseModel):
    id: int
    email: str
    role: InvitableRole
    expires_at: datetime
    status: Literal["pending", "expired"]


class OrganizationWorkspaceRead(BaseModel):
    organization_id: int
    organization_name: str
    current_role: OrganizationRole
    members: list[OrganizationMemberRead]
    invitations: list[OrganizationInvitationRead]


class OrganizationInvitationCreated(BaseModel):
    id: int
    email: str
    role: InvitableRole
    expires_at: datetime
    email_delivery_configured: bool
    invitation_url: str | None = None


class OrganizationMessage(BaseModel):
    message: str
