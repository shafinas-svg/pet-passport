import secrets
from datetime import timedelta

from argon2.exceptions import VerifyMismatchError
from fastapi import APIRouter, Depends, Request
from sqlalchemy import delete, func, select
from sqlalchemy.exc import IntegrityError

from .common import (Active, Fields, TTL, administrator, digest, go, hasher, now,
                     page, require_empty)
from .db import DB
from .models import LoginSession, Pet, User
from .schemas import Login, Register, validate

router = APIRouter()


def open_session(request, user, db):
    old = request.session.get("token", "")
    db.execute(delete(LoginSession).where(
        (LoginSession.expires <= now()) | (LoginSession.digest == digest(old))))
    token = secrets.token_urlsafe(32)
    db.add(LoginSession(digest=digest(token), user_id=user.id, expires=now() + timedelta(seconds=TTL)))
    db.commit()
    request.session.clear()
    request.session["token"] = token
    return go(request, "/")


@router.get("/login")
@router.get("/register")
def auth_page(request: Request):
    return page(request, "auth.html", register=request.url.path == "/register", data={})


@router.post("/register")
def register(request: Request, db: DB, values: Fields):
    try:
        data = validate(Register, values)
        user = User(name=data.name, email=data.email, password_hash=hasher.hash(data.password))
        db.add(user)
        db.flush()
        return open_session(request, user, db)
    except IntegrityError:
        db.rollback()
        error = "Эта почта уже зарегистрирована."
    except ValueError as exc:
        error = str(exc)
    return page(request, "auth.html", 422, register=True, data=values, error=error)


@router.post("/login")
def login(request: Request, db: DB, values: Fields):
    try:
        data = validate(Login, values)
        user = db.scalar(select(User).where(User.email == data.email))
        if user and hasher.verify(user.password_hash, data.password):
            return open_session(request, user, db)
    except VerifyMismatchError:
        pass
    except ValueError as exc:
        return page(request, "auth.html", 422, register=False, data=values, error=str(exc))
    return page(request, "auth.html", 401, register=False, data=values, error="Неверная почта или пароль.")


@router.post("/logout")
def logout(request: Request, db: DB, user: Active, values: Fields):
    require_empty(values)
    db.execute(delete(LoginSession).where(LoginSession.digest == digest(request.session["token"])))
    db.commit()
    request.session.clear()
    return go(request, "/login")


@router.get("/users", dependencies=[Depends(administrator)])
def users(request: Request, db: DB):
    rows = db.execute(select(User, func.count(Pet.id)).outerjoin(Pet).group_by(User.id).order_by(User.id)).all()
    return page(request, "users.html", rows=rows)
