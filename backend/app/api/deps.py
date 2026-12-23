from typing import Annotated

from fastapi import Cookie, Depends
from sqlalchemy.orm import Session

from app.db.session import get_session
from app.models import AccountUser
from app.services.auth import current_user


def require_account(
    session: Annotated[Session, Depends(get_session)],
    session_token: Annotated[str | None, Cookie(alias="lecortar_session")] = None,
) -> AccountUser:
    return current_user(session_token, session)
