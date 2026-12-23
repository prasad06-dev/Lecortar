import hashlib
import secrets
from datetime import UTC, datetime, timedelta

from fastapi import HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.models import (
    AccountUser,
    Organization,
    OrganizationInvitation,
    OrganizationMembership,
)
from app.services.auth import _as_utc, _send

INVITATION_LIFETIME = timedelta(days=7)


def _digest(value: str) -> str:
    return hashlib.sha256(value.encode()).hexdigest()


def _membership(session: Session, user: AccountUser) -> OrganizationMembership:
    if user.organization_id is None:
        raise HTTPException(403, "A business organization membership is required")
    membership = session.scalar(
        select(OrganizationMembership).where(
            OrganizationMembership.organization_id == user.organization_id,
            OrganizationMembership.user_id == user.id,
        )
    )
    if membership is None:
        raise HTTPException(403, "An active business organization membership is required")
    return membership


def _authorize(session: Session, user: AccountUser, allowed: set[str]) -> OrganizationMembership:
    membership = _membership(session, user)
    if membership.role not in allowed:
        raise HTTPException(403, "Your organization role cannot perform this action")
    return membership


def _invitation_status(invitation: OrganizationInvitation, now: datetime) -> str:
    return "expired" if _as_utc(invitation.expires_at) <= now else "pending"


def workspace(session: Session, user: AccountUser) -> dict:
    membership = _membership(session, user)
    organization = session.get(Organization, membership.organization_id)
    if organization is None:
        raise HTTPException(403, "Organization no longer exists")
    members = session.execute(
        select(OrganizationMembership, AccountUser)
        .join(AccountUser, AccountUser.id == OrganizationMembership.user_id)
        .where(OrganizationMembership.organization_id == organization.id)
        .order_by(OrganizationMembership.created_at, OrganizationMembership.id)
    ).all()
    now = datetime.now(UTC)
    invitations = session.scalars(
        select(OrganizationInvitation)
        .where(
            OrganizationInvitation.organization_id == organization.id,
            OrganizationInvitation.accepted_at.is_(None),
            OrganizationInvitation.rejected_at.is_(None),
            OrganizationInvitation.revoked_at.is_(None),
        )
        .order_by(OrganizationInvitation.created_at)
    ).all()
    return {
        "organization_id": organization.id,
        "organization_name": organization.name,
        "current_role": membership.role,
        "members": [
            {
                "user_id": row.id,
                "email": account.email,
                "role": row.role,
                "joined_at": row.created_at,
            }
            for row, account in members
        ],
        "invitations": [
            {
                "id": item.id,
                "email": item.invited_email,
                "role": item.role,
                "expires_at": item.expires_at,
                "status": _invitation_status(item, now),
            }
            for item in invitations
        ],
    }


def create_invitation(
    session: Session, actor: AccountUser, email: str, role: str
) -> tuple[OrganizationInvitation, bool, str]:
    membership = _authorize(session, actor, {"owner", "admin"})
    organization = session.scalar(
        select(Organization).where(Organization.id == membership.organization_id).with_for_update()
    )
    if organization is None:
        raise HTTPException(404, "Organization not found")
    now = datetime.now(UTC)
    existing = session.scalar(
        select(OrganizationMembership.id)
        .join(AccountUser, AccountUser.id == OrganizationMembership.user_id)
        .where(
            OrganizationMembership.organization_id == organization.id,
            AccountUser.email == email,
        )
    )
    if existing is not None:
        raise HTTPException(409, "This account is already a member of the organization")
    pending = session.scalar(
        select(OrganizationInvitation.id).where(
            OrganizationInvitation.organization_id == organization.id,
            OrganizationInvitation.invited_email == email,
            OrganizationInvitation.accepted_at.is_(None),
            OrganizationInvitation.rejected_at.is_(None),
            OrganizationInvitation.revoked_at.is_(None),
            OrganizationInvitation.expires_at > now,
        )
    )
    if pending is not None:
        raise HTTPException(409, "A pending invitation already exists for this email")
    raw_token = secrets.token_urlsafe(40)
    invitation = OrganizationInvitation(
        organization_id=organization.id,
        invited_email=email,
        role=role,
        token_hash=_digest(raw_token),
        invited_by_user_id=actor.id,
        expires_at=now + INVITATION_LIFETIME,
    )
    session.add(invitation)
    session.commit()
    session.refresh(invitation)
    settings = get_settings()
    link = f"{settings.public_app_url.rstrip('/')}/team/invitation#token={raw_token}"
    sent = _send(settings, email, f"Join {organization.name} on Lecortar", link)
    return invitation, sent, link


def _lock_invitation(session: Session, token: str) -> OrganizationInvitation:
    invitation = session.scalar(
        select(OrganizationInvitation)
        .where(OrganizationInvitation.token_hash == _digest(token))
        .with_for_update()
    )
    now = datetime.now(UTC)
    if (
        invitation is None
        or invitation.accepted_at is not None
        or invitation.rejected_at is not None
        or invitation.revoked_at is not None
        or _as_utc(invitation.expires_at) <= now
    ):
        raise HTTPException(400, "Invitation is invalid, expired, or no longer active")
    return invitation


def accept_invitation(session: Session, user: AccountUser, token: str) -> dict:
    invitation = _lock_invitation(session, token)
    if invitation.invited_email != user.email:
        raise HTTPException(403, "This invitation was sent to a different email address")
    if user.organization_id is not None and user.organization_id != invitation.organization_id:
        raise HTTPException(409, "This account already belongs to another organization")
    current = session.scalar(
        select(OrganizationMembership).where(
            OrganizationMembership.organization_id == invitation.organization_id,
            OrganizationMembership.user_id == user.id,
        )
    )
    if current is not None:
        raise HTTPException(409, "This account is already a member of the organization")
    membership = OrganizationMembership(
        organization_id=invitation.organization_id,
        user_id=user.id,
        role=invitation.role,
    )
    user.organization_id = invitation.organization_id
    user.account_type = "business"
    invitation.accepted_at = datetime.now(UTC)
    session.add(membership)
    session.commit()
    return {"message": "Invitation accepted. You joined the organization."}


def reject_invitation(session: Session, user: AccountUser, token: str) -> dict:
    invitation = _lock_invitation(session, token)
    if invitation.invited_email != user.email:
        raise HTTPException(403, "This invitation was sent to a different email address")
    invitation.rejected_at = datetime.now(UTC)
    session.commit()
    return {"message": "Invitation declined."}


def revoke_invitation(session: Session, actor: AccountUser, invitation_id: int) -> None:
    membership = _authorize(session, actor, {"owner", "admin"})
    invitation = session.scalar(
        select(OrganizationInvitation)
        .where(
            OrganizationInvitation.id == invitation_id,
            OrganizationInvitation.organization_id == membership.organization_id,
        )
        .with_for_update()
    )
    if invitation is None:
        raise HTTPException(404, "Invitation not found")
    if any((invitation.accepted_at, invitation.rejected_at, invitation.revoked_at)):
        raise HTTPException(409, "Invitation is no longer pending")
    invitation.revoked_at = datetime.now(UTC)
    session.commit()


def update_member_role(session: Session, actor: AccountUser, user_id: int, role: str) -> None:
    organization_membership = _authorize(session, actor, {"owner"})
    target = session.scalar(
        select(OrganizationMembership)
        .where(
            OrganizationMembership.organization_id == organization_membership.organization_id,
            OrganizationMembership.user_id == user_id,
        )
        .with_for_update()
    )
    if target is None:
        raise HTTPException(404, "Organization member not found")
    if target.role == "owner":
        raise HTTPException(409, "The organization owner role cannot be changed")
    target.role = role
    session.commit()


def remove_member(session: Session, actor: AccountUser, user_id: int) -> None:
    organization_membership = _authorize(session, actor, {"owner"})
    if user_id == actor.id:
        raise HTTPException(409, "The owner cannot remove their own membership")
    target = session.scalar(
        select(OrganizationMembership)
        .where(
            OrganizationMembership.organization_id == organization_membership.organization_id,
            OrganizationMembership.user_id == user_id,
        )
        .with_for_update()
    )
    if target is None:
        raise HTTPException(404, "Organization member not found")
    if target.role == "owner":
        raise HTTPException(409, "The organization owner cannot be removed")
    user = session.get(AccountUser, user_id)
    session.delete(target)
    if user is not None and user.organization_id == organization_membership.organization_id:
        user.organization_id = None
        user.account_type = "individual"
    session.commit()
