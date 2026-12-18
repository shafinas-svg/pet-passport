"""Модульные тесты. Сервер и база данных не нужны."""
from datetime import date, timedelta

import pytest

from app.schemas import Login, PetForm, RecordForm, Register, read_csv, validate

BASE = dict(name=" Луна ", species="Кошка", sex="Самка", birth="2022-01-02")
HEADER = "name;species;breed;sex;birth;color;chip;notes\n"
ROW = "Луна;Кошка;;Самка;2022-01-02;;123456789012345;Спокойная\n"


def test_spaces_and_chip():
    result = validate(PetForm, dict(BASE, chip=" "))
    assert result.name == "Луна" and result.chip is None


def test_future_birth():
    with pytest.raises(ValueError, match="рождения"):
        validate(PetForm, dict(BASE, birth=date.today() + timedelta(days=1)))


def test_chip_length_and_digits():
    for chip in ("12", "12345678901234A", "0000000000000000"):
        with pytest.raises(ValueError, match="15 цифр"):
            validate(PetForm, dict(BASE, chip=chip))


def test_unknown_species():
    with pytest.raises(ValueError, match="Вид"):
        validate(PetForm, dict(BASE, species="Неизвестный"))


def test_registration_cannot_set_role():
    with pytest.raises(ValueError, match="Лишнее поле"):
        validate(Register, dict(email="user@example.com", password="password", name="Иван", role="admin"))


def test_email_normalization():
    user = validate(Login, dict(email=" User@Example.com ", password=" 1Secret! "))
    assert user.email == "user@example.com" and user.password == " 1Secret! "


def test_repeat_after_procedure():
    with pytest.raises(ValueError, match="Повтор"):
        validate(RecordForm, dict(day="2025-03-03", kind="Осмотр", title="УЗИ", follow_up="2025-03-02"))


def test_import_utf8_bom():
    pets = read_csv((HEADER + ROW).encode("utf-8-sig"))
    assert len(pets) == 1 and pets[0].name == "Луна" and pets[0].birth == date(2022, 1, 2)


def test_import_wrong_header():
    with pytest.raises(ValueError, match="Заголовок"):
        read_csv(b"email;password")


def test_import_duplicate_chip():
    with pytest.raises(ValueError, match="Строка 3"):
        read_csv((HEADER + ROW + ROW).encode())


def test_empty_csv():
    with pytest.raises(ValueError, match="хотя бы"):
        read_csv(HEADER.encode())


def test_file_size():
    with pytest.raises(ValueError, match="256"):
        read_csv(b"x" * 262145)
