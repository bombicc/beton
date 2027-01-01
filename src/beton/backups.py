"""A copy of the journal for each day, and the way back to one."""

import logging
import shutil
import sqlite3
from contextlib import closing, suppress
from datetime import date, datetime, timedelta
from pathlib import Path

DAYS_KEPT = 14
DAY, MOMENT = "%Y-%m-%d", "%Y-%m-%d %H-%M-%S"  # how the copies are called


def back_up(folder: Path) -> None:
    """Copy the journal once a day. If that fails, you can still use Beton."""
    journal, copies = folder / "beton.db", folder / "backups"
    copy, unfinished = copies / f"{date.today()}.db", copies / "unfinished"
    if not journal.exists() or copy.exists():
        return
    try:
        copies.mkdir(exist_ok=True)
        unfinished.unlink(missing_ok=True)
        with closing(sqlite3.connect(journal)) as old, closing(sqlite3.connect(unfinished)) as new:
            old.backup(new)
            [health] = new.execute("PRAGMA quick_check(1)").fetchone()
        if health != "ok":
            raise sqlite3.DatabaseError(health)  # the older copies are better
        unfinished.replace(copy)
        for old in sorted(copies.glob("????-??-??.db"))[:-DAYS_KEPT]:
            old.unlink()
    except (OSError, sqlite3.Error) as error:
        logging.getLogger(__name__).warning("No copy of today: %s", error)


def get_copies(folder: Path) -> dict[str, datetime]:
    """The copies you can go back to, newest first: one for each day, and one from each return."""
    found = {}
    for copy in (folder / "backups").glob("????-??-??*.db"):
        for name in (DAY, MOMENT):
            with suppress(ValueError):
                found[copy.stem] = datetime.strptime(copy.stem, name)
    return dict(sorted(found.items(), reverse=True))


def put_back(folder: Path, name: str) -> None:
    """Put a copy in the place of the journal. What was there becomes a copy too."""
    journal, copies, new = folder / "beton.db", folder / "backups", folder / "beton.new"
    shutil.copy(copies / f"{name}.db", new)
    before = copies / f"{datetime.now():{MOMENT}}.db"
    for end in ("", "-journal"):  # SQLite would use what is left of a crash on the copy
        with suppress(FileNotFoundError):
            Path(f"{journal}{end}").replace(f"{before}{end}")
    new.replace(journal)
    oldest = f"{date.today() - timedelta(days=DAYS_KEPT)}"
    for copy in copies.glob("????-??-?? *.db"):
        if copy.stem < oldest:
            copy.unlink()
