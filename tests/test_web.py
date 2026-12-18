"""Запросы к FastAPI и настоящему PostgreSQL во временной схеме."""
import re
from uuid import uuid4

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, select
from sqlalchemy.orm import Session
from sqlalchemy.schema import CreateSchema, DropSchema

from app import main
from app.db import ROOT, engine, get_db
from app.models import Favorite, Pet, Record, User

ACCOUNT = dict(name="Иван", email="ivan@example.com", password="Pet-test-42")
PET = dict(name="Рыжик", species="Кошка", sex="Самец", birth="2021-01-01", chip="123456789012345")


@pytest.fixture()
def client(monkeypatch):
    schema = "check_" + uuid4().hex
    with engine.begin() as conn:
        conn.execute(CreateSchema(schema))
    isolated = create_engine(engine.url, connect_args={"options": f"-csearch_path={schema}"})

    def test_db():
        with Session(isolated) as db:
            yield db

    monkeypatch.setattr(main, "engine", isolated)
    main.app.dependency_overrides[get_db] = test_db
    try:
        with TestClient(main.app) as browser:
            browser.engine = isolated
            yield browser
    finally:
        main.app.dependency_overrides.clear()
        isolated.dispose()
        with engine.begin() as conn:
            conn.execute(DropSchema(schema, cascade=True))


def post(client, url, data=None, files=None):
    html = client.get("/login").text
    token = re.search('name="csrf" value="([^"]+)"', html)[1]
    return client.post(url, data={"csrf": token, **(data or {})}, files=files)


def signup(client):
    assert "Паспорта питомцев" in post(client, "/register", ACCOUNT).text


def test_sessions_and_logout(client):
    assert client.get("/").url.path == "/login"
    signup(client)
    cookie = client.cookies.get("lapki")
    assert post(client, "/logout").url.path == "/login"
    client.cookies.clear()
    client.cookies.set("lapki", cookie, domain="testserver.local", path="/")
    assert client.get("/").url.path == "/login"
    login = dict(email=ACCOUNT["email"], password=ACCOUNT["password"])
    assert post(client, "/login", dict(login, password="wrong-123")).status_code == 401
    assert post(client, "/login", login).url.path == "/"


def test_crud_and_cascade(client):
    signup(client)
    assert post(client, "/pets/new", PET).url.path == "/pets/1"
    assert "Рыжик" in client.get("/").text
    assert "Марс" in post(client, "/pets/1/edit", dict(PET, name="Марс")).text
    assert post(client, "/pets/1/favorite").json() == {"favorite": True}
    record = dict(day="2024-12-01", title="Контроль", kind="Осмотр", follow_up="2025-01-01")
    assert "Контроль" in post(client, "/pets/1/records", record).text
    assert "Контроль" in client.get("/calendar").text
    assert "Вернуть" in post(client, "/pets/1/records/1/toggle").text
    assert post(client, "/pets/1/edit", dict(PET, birth="2025-01-01")).status_code == 422
    assert post(client, "/pets/1/delete").url.path == "/"
    assert client.get("/pets/1").status_code == 404
    with Session(client.engine) as db:
        for cls in (Record, Favorite, Pet):
            assert db.scalar(select(cls)) is None


def test_owner_boundaries_and_admin(client):
    signup(client)
    post(client, "/pets/new", PET)
    post(client, "/logout")
    post(client, "/register", dict(ACCOUNT, email="editor@example.com"))
    assert "Рыжик" not in client.get("/").text
    assert client.get("/pets/1").status_code == 403
    assert post(client, "/pets/1/delete").status_code == 403
    assert client.get("/users").status_code == 403
    with Session(client.engine) as db:
        db.get(User, 2).role = "admin"
        db.commit()
    assert "Рыжик" in client.get("/pets/1").text
    assert "ivan@example.com" in client.get("/users").text


def test_csv_transaction(client):
    signup(client)
    sample = (ROOT / "examples/pets.csv").read_bytes()
    files = {"file": ("sample.csv", sample, "text/csv")}
    assert "Ириска" in post(client, "/import", files=files).text
    assert post(client, "/import", files=files).status_code == 422
    assert client.get("/").text.count("Пиксель</a>") == 1
    assert post(client, "/import", files={"file": ("bad.csv", b"xx")}).status_code == 422


def test_csrf_and_invalid_input(client):
    signup(client)
    assert client.post("/pets/new", data=PET).status_code == 403
    assert client.get("/pets/-5").status_code == 400
    assert post(client, "/pets/new", dict(PET, owner_id=100)).status_code == 422
    assert post(client, "/pets/new", dict(PET, chip="bad")).status_code == 422
    assert post(client, "/pets/new", dict(PET, name="<script>")).text.count("&lt;script&gt;") > 0
