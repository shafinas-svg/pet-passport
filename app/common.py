import hashlib
import secrets
from datetime import date, datetime, timezone
from typing import Annotated

from argon2 import PasswordHasher
from fastapi import Depends, HTTPException, Path, Request
from fastapi.responses import RedirectResponse
from fastapi.templating import Jinja2Templates
from sqlalchemy import select
from sqlalchemy.orm import joinedload, selectinload

from .db import DB, ROOT
from .models import LoginSession, Pet, User
from .schemas import KINDS, SEXES, SPECIES

hasher = PasswordHasher()
TTL = 30 * 24 * 3600
templates = Jinja2Templates(directory=ROOT / "app/templates")
templates.env.globals.update(species=SPECIES, sexes=SEXES, kinds=KINDS)
ID = Annotated[int, Path(gt=0, le=2147483647)]


def now():
    return datetime.now(timezone.utc).replace(tzinfo=None)


def digest(token):
    return hashlib.sha256(token.encode()).hexdigest()


def page(request, template, status=200, **values):
    context = dict(user=getattr(request.state, "user", None), today=date.today(),
                   csrf=request.session.setdefault("csrf", secrets.token_hex(24)),
                   success=request.session.pop("success", None))
    return templates.TemplateResponse(request, template, {**context, **values}, status_code=status)


def go(request, path, message=""):
    if message:
        request.session["success"] = message
    return RedirectResponse(path, status_code=303)


def current_user(request: Request, db: DB):
    token = request.session.get("token")
    session = db.get(LoginSession, digest(token)) if token else None
    if not session or session.expires <= now():
        request.session.clear()
        raise HTTPException(401)
    request.state.user = session.user
    return session.user


Active = Annotated[User, Depends(current_user)]


def administrator(user: Active):
    if user.role != "admin":
        raise HTTPException(403)
    return user


def visible_pets(user):
    query = select(Pet).options(joinedload(Pet.owner), selectinload(Pet.records))
    if user.role != "admin":
        query = query.where(Pet.owner_id == user.id)
    return query.order_by(Pet.id.desc())


def get_pet(pet_id: ID, db: DB, user: Active):
    pet = db.get(Pet, pet_id)
    if not pet:
        raise HTTPException(404)
    if user.role != "admin" and user.id != pet.owner_id:
        raise HTTPException(403)
    return pet


Passport = Annotated[Pet, Depends(get_pet)]


async def checked_form(request: Request):
    form = await request.form(max_fields=16, max_files=1, max_part_size=8192)
    if len(form) != len(form.multi_items()):
        raise HTTPException(400)
    values = dict(form)
    token = values.pop("csrf", None)
    if not isinstance(token, str) or not secrets.compare_digest(
            token.encode(), request.session.get("csrf", "!").encode()) or "csrf" not in request.session:
        raise HTTPException(403, "Обновите страницу и отправьте форму ещё раз.")
    try:
        yield values
    finally:
        await form.close()


Fields = Annotated[dict, Depends(checked_form)]


def require_empty(data):
    if data:
        raise HTTPException(400)
