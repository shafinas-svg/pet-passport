"""Запускать отдельно через python seed.py. Повторный запуск сохраняет изменения."""
from datetime import date, timedelta

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.common import hasher
from app.db import Base, engine
from app.models import Favorite, Pet, Record, User


def seed():
    Base.metadata.create_all(engine)
    with Session(engine) as db, db.begin():
        def account(name, email, password, role="owner"):
            if db.scalar(select(User).where(User.email == email)):
                return None
            user = User(name=name, email=email, password_hash=hasher.hash(password), role=role)
            db.add(user)
            db.flush()
            return user

        account("Администратор", "admin@example.com", "Admin-512!", "admin")
        anna = account("Анна", "anna@example.com", "Lapki-512!")
        oleg = account("Олег", "oleg@example.com", "Oleg-512!")

        def add(owner, name, species, breed, sex, birth, color, number, note, kind, title, days):
            if owner is None:
                return
            pet = Pet(owner_id=owner.id, name=name, species=species, breed=breed, sex=sex,
                      birth=date.fromisoformat(birth), color=color, chip=number, notes=note)
            db.add(pet)
            db.flush()
            db.add(Record(pet_id=pet.id, kind=kind, title=title, clinic="Добрый доктор",
                          day=date.today() - timedelta(days=45),
                          follow_up=date.today() + timedelta(days=days) if days is not None else None))
            return pet

        add(oleg, "Бим", "Собака", "Бигль", "Самец", "2022-05-07", "Триколор",
            "900000000000101", "", "Осмотр", "Контроль веса", 10)
        add(anna, "Киви", "Птица", "Корелла", "Самец", "2024-02-01", "Серый",
            None, "Ручной, откликается на свист.", "Осмотр", "Плановый осмотр", None)
        add(anna, "Плюша", "Кролик", "Вислоухий баран", "Самка", "2023-08-21", "Белый",
            None, "Любит прятаться в домике.", "Осмотр", "Проверка зубов", 21)
        add(anna, "Ричи", "Собака", "Вельш-корги", "Самец", "2021-11-02", "Рыже-белый",
            "900000000000103", "Любит долгие прогулки.", "Обработка", "Обработка от клещей", 8)
        cat = add(anna, "Луна", "Кошка", "Британская", "Самка", "2022-03-16", "Серый",
                  "900000000000104", "Спокойнее переносит поездки в закрытой переноске.",
                  "Прививка", "Комплексная вакцинация", 3)
        if cat:
            db.add(Favorite(user_id=anna.id, pet_id=cat.id))
            db.add(Record(pet_id=cat.id, day=date.today() - timedelta(days=120), kind="Осмотр",
                          title="Плановый осмотр", clinic="Лапа"))
    print("Демонстрационные данные готовы.")


if __name__ == "__main__":
    seed()
