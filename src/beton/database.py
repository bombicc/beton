"""Opening and reading the database."""

import unicodedata
from collections.abc import Iterator
from contextlib import suppress
from functools import cache
from pathlib import Path
from threading import Lock
from typing import Annotated

from fastapi import Depends, HTTPException
from sqlalchemy import event, insert
from sqlalchemy.exc import DatabaseError
from sqlmodel import Session, SQLModel, create_engine, select

from beton import tables  # noqa: F401  (creating the database needs to know every table)
from beton.backups import back_up, put_back
from beton.preferences import data_dir
from beton.upgrade import upgrade_database

# Written differently, but searched for like this. The same as in app.js.
ALIKE = str.maketrans("‘’“”„łøđ", '\'\'"""lod')  # noqa: RUF001
opening = Lock()


@cache
def open_database(folder: Path):
    """Open the database in a folder, creating it the first time."""
    folder.mkdir(parents=True, exist_ok=True)
    # Without the parameters, an error in the terminal doesn't show what you wrote.
    engine = create_engine(f"sqlite:///{folder / 'beton.db'}", hide_parameters=True)
    event.listen(engine, "connect", lambda opened, _: opened.create_function("plain", 1, plain))
    try:
        SQLModel.metadata.create_all(engine)
        with engine.begin() as connection:
            connection.exec_driver_sql("BEGIN")  # all of it or nothing
            upgrade_database(connection)
    except DatabaseError:
        engine.dispose()  # Windows can't move a file that is still open
        raise
    return engine


def plain(text: str) -> str:
    """Text without accents and capitals, so that searching for "cafe" finds "Café".

    Phones type curly quotes, so those are the same as straight ones.
    """
    letters = unicodedata.normalize("NFD", text.lower().translate(ALIKE))
    return "".join(letter for letter in letters if not unicodedata.combining(letter))


def get_session() -> Iterator[Session]:
    with opening:  # only one request may create the database
        back_up(data_dir())
        engine = open_database(data_dir())
    with Session(engine) as session:
        yield session


def go_back(name: str) -> None:
    """Return to a copy of an earlier day."""
    with opening:
        with suppress(DatabaseError):  # it may be damaged
            open_database(data_dir()).dispose()
        open_database.cache_clear()
        put_back(data_dir(), name)


Database = Annotated[Session, Depends(get_session)]


def is_unused(database: Session, table: type[SQLModel]) -> bool:
    """Whether nothing is saved in a table, so its page can show examples."""
    return database.exec(select(table).limit(1)).first() is None


def find[Row: SQLModel](database: Session, table: type[Row], key: object) -> Row:
    """Get one row, or answer "not found"."""
    row = database.get(table, key)
    if row is None:
        raise HTTPException(status_code=404)
    return row


def save_row(database: Session, row: SQLModel) -> None:
    """Write a row, replacing the one with the same key. Safe when two saves overlap."""
    database.exec(insert(type(row)).prefix_with("OR REPLACE").values(**row.model_dump()))
    database.commit()
