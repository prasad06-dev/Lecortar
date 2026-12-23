from typing import Annotated

from fastapi import APIRouter, Cookie, Depends, Request, Response
from sqlalchemy.orm import Session

from app.api.deps import require_account
from app.core.config import get_settings
from app.db.session import get_session
from app.models import AccountUser
from app.schemas.auth import (
    AccountRead,
    AuthMessage,
    ChallengeRequest,
    ForgotPasswordRequest,
    LoginRequest,
    PasswordResetRequest,
    RegisterRequest,
)
from app.services.abuse_controls import client_ip, consume_rate_limit
from app.services.auth import (
    SESSION_COOKIE,
    SESSION_LIFETIME,
    login,
    logout,
    public_account,
    register,
    request_password_reset,
    reset_password,
)

router = APIRouter(prefix="/auth", tags=["authentication"])


def _protect(request: Request, session: Session, scope: str) -> None:
    settings = get_settings()
    consume_rate_limit(session, settings, scope, client_ip(request, settings))


@router.post("/register", response_model=AuthMessage, status_code=201)
def register_account(
    payload: RegisterRequest, request: Request, session: Annotated[Session, Depends(get_session)]
):
    _protect(request, session, "auth")
    return register(payload, session)


@router.post("/verify-email", response_model=AuthMessage, deprecated=True)
def verify_account(
    payload: ChallengeRequest,
    request: Request,
    session: Annotated[Session, Depends(get_session)],
):
    _protect(request, session, "auth")
    # Retain this route for older clients and email links. Email ownership is no
    # longer a prerequisite, and this compatibility response does not mutate accounts.
    return {"message": "Email verification is no longer required. You can sign in."}


@router.post("/login", response_model=AccountRead)
def login_account(
    payload: LoginRequest,
    request: Request,
    response: Response,
    session: Annotated[Session, Depends(get_session)],
):
    _protect(request, session, "auth")
    user, token = login(payload.email, payload.password, session)
    settings = get_settings()
    response.set_cookie(
        SESSION_COOKIE,
        token,
        max_age=int(SESSION_LIFETIME.total_seconds()),
        httponly=True,
        secure=settings.environment == "production",
        samesite="lax",
        path="/",
    )
    return public_account(user, session)


@router.post("/logout", response_model=AuthMessage)
def logout_account(
    response: Response,
    session: Annotated[Session, Depends(get_session)],
    session_token: Annotated[str | None, Cookie(alias=SESSION_COOKIE)] = None,
):
    logout(session_token, session)
    response.delete_cookie(
        SESSION_COOKIE,
        path="/",
        secure=get_settings().environment == "production",
        httponly=True,
        samesite="lax",
    )
    return {"message": "Signed out."}


@router.get("/me", response_model=AccountRead)
def account_me(
    account: Annotated[AccountUser, Depends(require_account)],
    session: Annotated[Session, Depends(get_session)],
):
    return public_account(account, session)


@router.post("/forgot-password", response_model=AuthMessage)
def forgot_password(
    payload: ForgotPasswordRequest,
    request: Request,
    session: Annotated[Session, Depends(get_session)],
):
    _protect(request, session, "auth")
    request_password_reset(payload.email, session)
    return {"message": "If an account exists, password reset instructions have been sent."}


@router.post("/reset-password", response_model=AuthMessage)
def reset_account_password(
    payload: PasswordResetRequest,
    request: Request,
    session: Annotated[Session, Depends(get_session)],
):
    _protect(request, session, "auth")
    reset_password(payload.token, payload.new_password, session)
    return {"message": "Password changed. Sign in again."}
