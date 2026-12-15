from typing import Annotated

from fastapi import Cookie, Depends, HTTPException
from sqlalchemy.orm import Session

from lastro.auth.session import COOKIE, read_token
from lastro.config import get_settings
from lastro.db import get_session
from lastro.models import Role, User

SessionDep = Annotated[Session, Depends(get_session)]


def current_user(session: SessionDep, lastro_sessao: Annotated[str | None, Cookie(alias=COOKIE)] = None) -> User:
    uid = read_token(get_settings(), lastro_sessao) if lastro_sessao else None
    user = session.get(User, uid) if uid is not None else None
    if user is None or not user.active:
        raise HTTPException(status_code=401, detail="Entre para continuar.")
    return user


CurrentUser = Annotated[User, Depends(current_user)]


def require_role(*roles: Role):
    def check(user: CurrentUser) -> User:
        if user.role not in roles:
            raise HTTPException(status_code=403, detail="Seu perfil não tem acesso a esta ação.")
        return user

    return check
