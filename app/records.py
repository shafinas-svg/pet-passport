from datetime import date

from fastapi import APIRouter, HTTPException, Request

from .common import Active, Fields, ID, Passport, go, page, require_empty, visible_pets
from .db import DB
from .models import Record
from .schemas import RecordForm, validate

router = APIRouter()


@router.get("/calendar")
def calendar(request: Request, db: DB, user: Active):
    items = [(r, p) for p in db.scalars(visible_pets(user)) for r in p.records if r.follow_up]
    items.sort(key=lambda pair: (pair[0].done, pair[0].follow_up))
    return page(request, "calendar.html", items=items)


@router.post("/pets/{pet_id}/records")
def add_record(request: Request, db: DB, pet: Passport, values: Fields):
    try:
        data = validate(RecordForm, values)
        if data.day < pet.birth:
            raise ValueError("Процедура не может быть раньше рождения питомца.")
    except ValueError as exc:
        return page(request, "detail.html", 422, pet=pet, data=values, error=str(exc))
    db.add(Record(pet_id=pet.id, **data.model_dump()))
    db.commit()
    return go(request, f"/pets/{pet.id}", "Запись добавлена.")


def find_record(db, pet, record_id):
    record = db.get(Record, record_id)
    if not record or record.pet_id != pet.id:
        raise HTTPException(404)
    return record


@router.post("/pets/{pet_id}/records/{record_id}/delete")
def remove_record(request: Request, db: DB, pet: Passport, record_id: ID, values: Fields):
    require_empty(values)
    db.delete(find_record(db, pet, record_id))
    db.commit()
    return go(request, f"/pets/{pet.id}", "Запись удалена.")


@router.post("/pets/{pet_id}/records/{record_id}/toggle")
def toggle(request: Request, db: DB, pet: Passport, record_id: ID, values: Fields):
    require_empty(values)
    record = find_record(db, pet, record_id)
    if not record.follow_up:
        raise HTTPException(400)
    record.done = not record.done
    db.commit()
    return go(request, "/calendar", "Статус напоминания изменён.")
