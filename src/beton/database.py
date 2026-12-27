"""What the journal remembers, and where it is stored."""

import sqlite3
from collections.abc import Iterator
from datetime import date, time
from functools import cache
from pathlib import Path
from typing import Annotated

from fastapi import Depends
from sqlmodel import Field, Session, SQLModel, create_engine

from beton.preferences import data_dir

BACKUPS_KEPT = 14


class JournalPage(SQLModel, table=True):
    day: date = Field(primary_key=True)
    text: str = ""


class PlanItem(SQLModel, table=True):
    id: int | None = Field(default=None, primary_key=True)
    day: date = Field(index=True)
    title: str
    start: time | None = None
    end: time | None = None
    done: bool = False


class HabitCheck(SQLModel, table=True):
    day: date = Field(primary_key=True)
    habit: str = Field(primary_key=True)


@cache
def open_database(folder: Path):
    """Open the database in a folder, creating it the first time."""
    folder.mkdir(parents=True, exist_ok=True)
    back_up(folder)
    engine = create_engine(f"sqlite:///{folder / 'beton.db'}")
    SQLModel.metadata.create_all(engine)
    return engine


def back_up(folder: Path) -> None:
    """Copy the database once a day, keeping the most recent copies."""
    database = folder / "beton.db"
    copy = folder / "backups" / f"{date.today()}.db"
    if not database.exists() or copy.exists():
        return
    copy.parent.mkdir(exist_ok=True)
    with sqlite3.connect(database) as source, sqlite3.connect(copy) as target:
        source.backup(target)
    for old in sorted(copy.parent.glob("*.db"))[:-BACKUPS_KEPT]:
        old.unlink()


def get_session() -> Iterator[Session]:
    with Session(open_database(data_dir())) as session:
        yield session


Database = Annotated[Session, Depends(get_session)]
