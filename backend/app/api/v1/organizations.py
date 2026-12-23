from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Request, status
from sqlalchemy.orm import Session

from app.api.deps import require_account
from app.core.config import get_settings
from app.db.session import get_session
from app.models import AccountUser
from app.schemas.organizations import (
    OrganizationInvitationAction,
    OrganizationInvitationCreate,
    OrganizationInvitationCreated,
    OrganizationMessage,
    OrganizationRoleUpdate,
    OrganizationWorkspaceRead,
)
from app.services.abuse_controls import client_ip, consume_rate_limit
from app.services.organizations import (
    accept_invitation,
    create_invitation,
    reject_invitation,
    remove_member,
    revoke_invitation,
    update_member_role,
    workspace,
)

router = APIRouter(prefix="/organizations", tags=["organizations"])


def _protect(request: Request, session: Session) -> None:
    settings = get_settings()
    consume_rate_limit(session, settings, "lead", client_ip(request, settings))


@router.get("/workspace", response_model=OrganizationWorkspaceRead)
def organization_workspace(
    session: Annotated[Session, Depends(get_session)],
    account: Annotated[AccountUser, Depends(require_account)],
):
    return workspace(session, account)


@router.post(
    "/invitations",
    response_model=OrganizationInvitationCreated,
    status_code=status.HTTP_201_CREATED,
)
def invite_member(
    payload: OrganizationInvitationCreate,
    request: Request,
    session: Annotated[Session, Depends(get_session)],
    account: Annotated[AccountUser, Depends(require_account)],
):
    _protect(request, session)
    invitation, delivered, invitation_url = create_invitation(
        session, account, payload.email, payload.role
    )
    return {
        "id": invitation.id,
        "email": invitation.invited_email,
        "role": invitation.role,
        "expires_at": invitation.expires_at,
        "email_delivery_configured": delivered,
        "invitation_url": None if delivered else invitation_url,
    }


@router.post("/invitations/accept", response_model=OrganizationMessage)
def accept_member_invitation(
    payload: OrganizationInvitationAction,
    request: Request,
    session: Annotated[Session, Depends(get_session)],
    account: Annotated[AccountUser, Depends(require_account)],
):
    _protect(request, session)
    return accept_invitation(session, account, payload.token)


@router.post("/invitations/reject", response_model=OrganizationMessage)
def reject_member_invitation(
    payload: OrganizationInvitationAction,
    request: Request,
    session: Annotated[Session, Depends(get_session)],
    account: Annotated[AccountUser, Depends(require_account)],
):
    _protect(request, session)
    return reject_invitation(session, account, payload.token)


@router.delete("/invitations/{invitation_id}", status_code=status.HTTP_204_NO_CONTENT)
def revoke_member_invitation(
    invitation_id: int,
    session: Annotated[Session, Depends(get_session)],
    account: Annotated[AccountUser, Depends(require_account)],
):
    revoke_invitation(session, account, invitation_id)
    return None


@router.patch("/members/{user_id}", response_model=OrganizationMessage)
def change_member_role(
    user_id: int,
    payload: OrganizationRoleUpdate,
    session: Annotated[Session, Depends(get_session)],
    account: Annotated[AccountUser, Depends(require_account)],
):
    if user_id < 1:
        raise HTTPException(422, "Member ID must be positive")
    update_member_role(session, account, user_id, payload.role)
    return {"message": "Organization role updated."}


@router.delete("/members/{user_id}", status_code=status.HTTP_204_NO_CONTENT)
def remove_organization_member(
    user_id: int,
    session: Annotated[Session, Depends(get_session)],
    account: Annotated[AccountUser, Depends(require_account)],
):
    remove_member(session, account, user_id)
    return None
