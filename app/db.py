import os
from pathlib import Path
from typing import Annotated

from fastapi import Depends
from sqlalchemy import create_engine
from sqlalchemy.orm import DeclarativeBase, Session

ROOT = Path(__file__).resolve().parents[1]
STATE = ROOT / ".local"
STATE.mkdir(mode=0o700, exist_ok=True)


def database_url():
    if url := os.getenv("DATABASE_URL"):
        return url
    password = (STATE / "db_password").read_text().strip()
    return f"postgresql+psycopg://passport:{password}@127.0.0.1:55482/pets"


engine = create_engine(database_url(), pool_pre_ping=True)


class Base(DeclarativeBase):
    pass


def get_db():
    with Session(engine) as db:
        yield db


DB = Annotated[Session, Depends(get_db)]
