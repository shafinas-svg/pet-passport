import csv
import io
import re
from datetime import date, timedelta
from typing import Literal, get_args

from pydantic import BaseModel, ConfigDict, EmailStr, Field, ValidationError, field_validator, model_validator

Species = Literal["Кошка", "Собака", "Кролик", "Птица", "Другое"]
Sex = Literal["Самка", "Самец", "Неизвестен"]
Kind = Literal["Прививка", "Осмотр", "Обработка", "Анализы", "Другое"]
SPECIES = dict(zip(get_args(Species), ["cat", "dog", "rabbit", "bird", "other"]))
SEXES = get_args(Sex)
KINDS = get_args(Kind)
LABELS = dict(name="Имя или кличка", email="Почта", password="Пароль", species="Вид",
              breed="Порода", sex="Пол", birth="Дата рождения", color="Окрас", chip="Чип",
              notes="Заметки", day="Дата процедуры", kind="Тип записи", title="Описание",
              clinic="Клиника", follow_up="Дата повтора", file="Файл")


class Form(BaseModel):
    model_config = ConfigDict(extra="forbid")

    @field_validator("*", mode="before")
    @classmethod
    def clean(cls, value, info):
        if not isinstance(value, str):
            return value
        if re.search(r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f]", value):
            raise ValueError("Недопустимый символ.")
        if info.field_name == "password":
            return value
        value = value.strip()
        if info.field_name in ("chip", "follow_up") and not value:
            return None
        if info.field_name in ("day", "birth", "follow_up") and not re.fullmatch(r"[0-9]{4}-[0-9]{2}-[0-9]{2}", value):
            raise ValueError("Укажите дату в формате ГГГГ-ММ-ДД.")
        return value


class Login(Form):
    email: EmailStr = Field(max_length=254)
    password: str = Field(min_length=8, max_length=128)

    @field_validator("email")
    @classmethod
    def normalize(cls, value):
        return value.lower()

    @field_validator("password")
    @classmethod
    def password_ok(cls, value):
        if not value.strip():
            raise ValueError("Пароль не может состоять из пробелов.")
        return value


class Register(Login):
    name: str = Field(min_length=2, max_length=60)


class PetForm(Form):
    name: str = Field(min_length=1, max_length=50)
    species: Species
    breed: str = Field(default="", max_length=70)
    sex: Sex
    birth: date
    color: str = Field(default="", max_length=60)
    chip: str | None = Field(default=None, pattern=r"^[0-9]{15}$")
    notes: str = Field(default="", max_length=600)

    @field_validator("birth")
    @classmethod
    def birth_ok(cls, value):
        if not date(1900, 1, 1) <= value <= date.today():
            raise ValueError("Укажите дату с 1900 года по сегодняшний день.")
        return value


class RecordForm(Form):
    day: date
    kind: Kind
    title: str = Field(min_length=1, max_length=160)
    clinic: str = Field(default="", max_length=100)
    follow_up: date | None = None

    @model_validator(mode="after")
    def chronological(self):
        if self.day > date.today():
            raise ValueError("Дата проведённой процедуры не может быть в будущем.")
        if self.follow_up and not self.day < self.follow_up <= date.today() + timedelta(days=3650):
            raise ValueError("Повтор должен быть позже процедуры и в пределах ближайших 10 лет.")
        return self


def validate(schema, values):
    try:
        return schema.model_validate(values)
    except ValidationError as exc:
        error = exc.errors()[0]
        field = error["loc"][0] if error["loc"] else ""
        kind = error["type"]
        message = {"missing": "Обязательное поле.", "extra_forbidden": "Лишнее поле.",
                   "string_pattern_mismatch": "Нужно ровно 15 цифр.",
                   "literal_error": "Выберите значение из списка.",
                   "string_too_short": "Слишком короткое значение.",
                   "string_too_long": "Превышена допустимая длина."}.get(kind, "Проверьте значение.")
        if kind == "value_error":
            message = "Укажите корректный адрес." if field == "email" else str(error["ctx"]["error"])
        raise ValueError((LABELS.get(field, "Форма") + ". " if field else "") + message) from None


def read_csv(data: bytes):
    if len(data) > 262144:
        raise ValueError("Размер файла превышает 256 КБ.")
    try:
        text = data.decode("utf-8-sig")
    except UnicodeDecodeError:
        raise ValueError("Сохраните CSV в кодировке UTF-8.") from None
    reader = csv.DictReader(io.StringIO(text, newline=""), delimiter=";", strict=True)
    result, chips = [], set()
    try:
        if reader.fieldnames != list(PetForm.model_fields):
            raise ValueError("Заголовок не совпадает с образцом. Разделитель — точка с запятой.")
        for row in reader:
            if len(result) >= 100:
                raise ValueError("В файле больше 100 паспортов.")
            if None in row or None in row.values():
                raise ValueError("Неверное количество столбцов.")
            pet = validate(PetForm, row)
            if pet.chip:
                if pet.chip in chips:
                    raise ValueError("Номер чипа повторяется в файле.")
                chips.add(pet.chip)
            result.append(pet)
    except (csv.Error, ValueError) as exc:
        detail = "Ошибка кавычек или длины поля." if isinstance(exc, csv.Error) else str(exc)
        raise ValueError(f"Строка {max(1, reader.line_num)}. {detail}") from None
    if not result:
        raise ValueError("Добавьте хотя бы одну строку с данными.")
    return result
