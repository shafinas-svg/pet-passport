from datetime import date, datetime

from sqlalchemy import CheckConstraint, ForeignKey, String
from sqlalchemy.orm import Mapped, mapped_column, relationship

from .db import Base


class User(Base):
    __tablename__ = "users"
    __table_args__ = (CheckConstraint("role IN ('owner','admin')"),)
    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(60))
    email: Mapped[str] = mapped_column(String(254), unique=True)
    password_hash: Mapped[str]
    role: Mapped[str] = mapped_column(default="owner")


class LoginSession(Base):
    __tablename__ = "login_sessions"
    digest: Mapped[str] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"))
    expires: Mapped[datetime]
    user: Mapped[User] = relationship()


class Pet(Base):
    __tablename__ = "pets"
    id: Mapped[int] = mapped_column(primary_key=True)
    owner_id: Mapped[int] = mapped_column(ForeignKey("users.id"), index=True)
    name: Mapped[str] = mapped_column(String(50))
    species: Mapped[str]
    breed: Mapped[str]
    sex: Mapped[str]
    birth: Mapped[date]
    color: Mapped[str]
    chip: Mapped[str | None] = mapped_column(String(15), unique=True)
    notes: Mapped[str]
    owner: Mapped[User] = relationship()
    records: Mapped[list["Record"]] = relationship(
        order_by=lambda: (Record.day.desc(), Record.id.desc()), passive_deletes="all")

    @property
    def number(self):
        return f"LP-{self.id:05d}"

    @property
    def upcoming(self):
        return min((r for r in self.records if r.follow_up and not r.done),
                   key=lambda r: r.follow_up, default=None)


class Record(Base):
    __tablename__ = "records"
    __table_args__ = (CheckConstraint("follow_up IS NULL OR follow_up > day"),)
    id: Mapped[int] = mapped_column(primary_key=True)
    pet_id: Mapped[int] = mapped_column(ForeignKey("pets.id", ondelete="CASCADE"), index=True)
    day: Mapped[date]
    kind: Mapped[str]
    title: Mapped[str]
    clinic: Mapped[str]
    follow_up: Mapped[date | None]
    done: Mapped[bool] = mapped_column(default=False)
    pet: Mapped[Pet] = relationship(back_populates="records")


class Favorite(Base):
    __tablename__ = "favorites"
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), primary_key=True)
    pet_id: Mapped[int] = mapped_column(ForeignKey("pets.id", ondelete="CASCADE"), primary_key=True)
