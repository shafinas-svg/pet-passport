from fastapi import APIRouter, HTTPException, Request
from fastapi.responses import FileResponse
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from starlette.datastructures import UploadFile

from .common import Active, Fields, Passport, go, page, require_empty, visible_pets
from .db import DB, ROOT
from .models import Favorite, Pet
from .schemas import PetForm, read_csv, validate

router = APIRouter()
DUPLICATE = "Паспорт с таким номером чипа уже существует."


@router.get("/")
def index(request: Request, db: DB, user: Active):
    pets = db.scalars(visible_pets(user)).all()
    stars = set(db.scalars(select(Favorite.pet_id).where(Favorite.user_id == user.id)))
    return page(request, "index.html", pets=pets, stars=stars)


@router.get("/pets/new")
def new(request: Request, user: Active):
    return page(request, "pet_form.html", pet=None, data={})


@router.get("/pets/{pet_id}")
def detail(request: Request, pet: Passport):
    return page(request, "detail.html", pet=pet, data={})


@router.get("/pets/{pet_id}/edit")
def edit(request: Request, pet: Passport):
    return page(request, "pet_form.html", pet=pet, data=pet)


def save(request, db, user, values, pet=None):
    try:
        data = validate(PetForm, values)
        if pet is None:
            saved = Pet(owner_id=user.id, **data.model_dump())
            db.add(saved)
        else:
            if any(row.day < data.birth for row in pet.records):
                raise ValueError("Дата рождения позже первой процедуры.")
            saved = pet
            for key, value in data.model_dump().items():
                setattr(saved, key, value)
        db.commit()
        return go(request, f"/pets/{saved.id}", "Паспорт сохранён.")
    except IntegrityError:
        db.rollback()
        message = DUPLICATE
    except ValueError as exc:
        message = str(exc)
    return page(request, "pet_form.html", 422, pet=pet, data=values, error=message)


@router.post("/pets/new")
def create(request: Request, db: DB, user: Active, values: Fields):
    return save(request, db, user, values)


@router.post("/pets/{pet_id}/edit")
def update(request: Request, db: DB, user: Active, pet: Passport, values: Fields):
    return save(request, db, user, values, pet)


@router.post("/pets/{pet_id}/delete")
def remove(request: Request, db: DB, pet: Passport, values: Fields):
    require_empty(values)
    db.delete(pet)
    db.commit()
    return go(request, "/", "Паспорт и его медицинские записи удалены.")


@router.post("/pets/{pet_id}/favorite")
def favorite(db: DB, user: Active, pet: Passport, values: Fields):
    require_empty(values)
    item = db.get(Favorite, (user.id, pet.id))
    if item:
        db.delete(item)
    else:
        db.add(Favorite(user_id=user.id, pet_id=pet.id))
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(409)
    return {"favorite": item is None}


@router.get("/import")
def upload_page(request: Request, user: Active):
    return page(request, "import.html")


@router.get("/example.csv")
def sample(user: Active):
    return FileResponse(ROOT / "examples/pets.csv", filename="pets.csv", media_type="text/csv")


@router.post("/import")
def upload(request: Request, db: DB, user: Active, values: Fields):
    file = values.get("file")
    try:
        if (set(values) != {"file"} or not isinstance(file, UploadFile)
                or not (file.filename or "").lower().endswith(".csv")):
            raise ValueError("Выберите файл с расширением .csv.")
        rows = read_csv(file.file.read(262145))
        db.add_all([Pet(owner_id=user.id, **row.model_dump()) for row in rows])
        db.commit()
        return go(request, "/", f"Добавлено паспортов — {len(rows)}.")
    except IntegrityError:
        db.rollback()
        error = DUPLICATE
    except ValueError as exc:
        error = str(exc)
    return page(request, "import.html", 422, error=error + " Ничего не добавлено.")
