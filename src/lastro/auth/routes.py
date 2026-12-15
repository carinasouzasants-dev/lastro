from fastapi import APIRouter, HTTPException, Response
from pydantic import BaseModel
from sqlalchemy import func, select

from lastro.auth.deps import CurrentUser, SessionDep
from lastro.auth.passwords import hash_password, verify_password
from lastro.auth.session import COOKIE, make_token
from lastro.config import get_settings
from lastro.models import User

router = APIRouter(prefix="/api/auth", tags=["auth"])

# Hash de uma senha qualquer, para que e-mail inexistente custe o mesmo tempo que senha errada.
_DUMMY_HASH = hash_password("senha-que-nao-existe")


class LoginIn(BaseModel):
    email: str
    password: str


class UserOut(BaseModel):
    id: int
    name: str
    email: str
    role: str


def _out(u: User) -> UserOut:
    return UserOut(id=u.id, name=u.name, email=u.email, role=u.role.value)


@router.post("/login", response_model=UserOut)
def login(body: LoginIn, response: Response, session: SessionDep) -> UserOut:
    email = body.email.strip().lower()
    user = session.scalars(select(User).where(func.lower(User.email) == email)).one_or_none()
    ok = verify_password(body.password, user.password_hash if user else _DUMMY_HASH)
    if not (user and ok and user.active):
        raise HTTPException(status_code=401, detail="E-mail ou senha incorretos.")
    settings = get_settings()
    response.set_cookie(
        COOKIE, make_token(settings, user.id), max_age=settings.session_hours * 3600,
        httponly=True, samesite="lax", secure=not settings.is_local, path="/",
    )
    return _out(user)


@router.post("/logout", status_code=204)
def logout(response: Response) -> Response:
    response.delete_cookie(COOKIE, path="/")
    response.status_code = 204
    return response


@router.get("/me", response_model=UserOut)
def me(user: CurrentUser) -> UserOut:
    return _out(user)
